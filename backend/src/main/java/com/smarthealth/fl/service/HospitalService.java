package com.smarthealth.fl.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smarthealth.fl.dto.HospitalRegistrationRequest;
import com.smarthealth.fl.entity.Hospital;
import com.smarthealth.fl.repository.HospitalRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.io.File;
import java.net.HttpURLConnection;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.List;
import java.util.Map;

@Service
public class HospitalService {

    private final HospitalRepository hospitalRepository;
    private final ObjectMapper objectMapper = new ObjectMapper();

    @Value("${fl.engine.python-executable:python}")
    private String pythonExecutable;

    @Value("${fl.engine.working-dir:..}")
    private String workingDir;

    @Value("${fl.engine.client-manager-script:../fl_engine/client_manager.py}")
    private String clientManagerScript;

    public HospitalService(HospitalRepository hospitalRepository) {
        this.hospitalRepository = hospitalRepository;
    }

    public List<Hospital> listAllWithLiveConnectionStatus() {
        List<Hospital> hospitals = hospitalRepository.findAllByOrderByIdAsc();
        for (Hospital h : hospitals) {
            refreshLiveStatus(h);
        }
        return hospitals;
    }

    public void refreshLiveStatus(Hospital h) {
        try {
            URI uri = URI.create("http://" + h.getClientHost() + ":" + h.getClientPort() + "/health");
            HttpURLConnection conn = (HttpURLConnection) uri.toURL().openConnection();
            conn.setRequestMethod("GET");
            conn.setConnectTimeout(1500);
            conn.setReadTimeout(1500);
            if (conn.getResponseCode() == 200) {
                String body = new String(conn.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
                JsonNode node = objectMapper.readTree(body);
                if ("ONLINE".equals(node.path("status").asText()) && node.path("datasetVerified").asBoolean(false)) {
                    h.setConnectionStatus("ONLINE");
                    h.setClientPid(node.path("pid").asInt(0));
                    int samples = node.path("localSampleCount").asInt(0);
                    if (samples > 0 && !Integer.valueOf(samples).equals(h.getLocalSampleCount())) {
                        h.setLocalSampleCount(samples);
                        hospitalRepository.save(h);
                    }
                    return;
                }
            }
        } catch (Exception ignored) {
        }
        h.setConnectionStatus("OFFLINE");
        h.setClientPid(null);
    }

    @Transactional
    public Hospital registerHospital(HospitalRegistrationRequest req) {
        String code = req.getHospitalCode().trim().toUpperCase();
        if (hospitalRepository.findByHospitalCode(code).isPresent()) {
            throw new IllegalArgumentException("Hospital code already registered: " + code);
        }
        if (hospitalRepository.findByClientPort(req.getClientPort()).isPresent()) {
            throw new IllegalArgumentException("Client port already assigned to another hospital: " + req.getClientPort());
        }

        // Registration alone NEVER starts a Flower client or auto-approves participation
        Hospital h = new Hospital();
        h.setHospitalCode(code);
        h.setHospitalName(req.getHospitalName().trim());
        h.setLocation(req.getLocation().trim());
        h.setContactEmail(req.getContactEmail().trim());
        h.setClientHost(req.getClientHost() != null ? req.getClientHost().trim() : "127.0.0.1");
        h.setClientPort(req.getClientPort());
        h.setDatasetPath(req.getDatasetPath().trim());
        h.setApprovalStatus("PENDING");
        h.setSelectedForRound(false);
        h.setRegisteredAt(Instant.now());

        Hospital saved = hospitalRepository.save(h);
        refreshLiveStatus(saved);
        return saved;
    }

    @Transactional
    public Hospital approveHospital(Long id) {
        Hospital h = getById(id);
        h.setApprovalStatus("APPROVED");
        h.setApprovedAt(Instant.now());
        // Mandatory Rule 1: Approval does NOT automatically enable participation
        h.setSelectedForRound(false);
        Hospital saved = hospitalRepository.save(h);
        refreshLiveStatus(saved);
        return saved;
    }

    @Transactional
    public Hospital rejectHospital(Long id) {
        Hospital h = getById(id);
        h.setApprovalStatus("REJECTED");
        h.setSelectedForRound(false);
        Hospital saved = hospitalRepository.save(h);
        refreshLiveStatus(saved);
        return saved;
    }

    @Transactional
    public Hospital suspendHospital(Long id) {
        Hospital h = getById(id);
        h.setApprovalStatus("SUSPENDED");
        h.setSelectedForRound(false);
        Hospital saved = hospitalRepository.save(h);
        refreshLiveStatus(saved);
        return saved;
    }

    @Transactional
    public Hospital updateSelection(Long id, boolean selected) {
        Hospital h = getById(id);
        refreshLiveStatus(h);
        if (selected) {
            if (!"APPROVED".equals(h.getApprovalStatus())) {
                throw new IllegalStateException("Only APPROVED hospitals can be selected for training. Current status: " + h.getApprovalStatus());
            }
            if (!"ONLINE".equals(h.getConnectionStatus())) {
                throw new IllegalStateException("Cannot select " + h.getHospitalCode() + " because its Flower client process is OFFLINE. Start its client node first.");
            }
        }
        h.setSelectedForRound(selected);
        return hospitalRepository.save(h);
    }

    public Map<String, Object> startHospitalClientNode(Long id) {
        Hospital h = getById(id);
        try {
            ProcessBuilder pb = new ProcessBuilder(
                    pythonExecutable,
                    clientManagerScript,
                    "start",
                    "--hospital-code", h.getHospitalCode(),
                    "--hospital-name", h.getHospitalName(),
                    "--port", String.valueOf(h.getClientPort()),
                    "--data-path", h.getDatasetPath()
            );
            pb.directory(new File(workingDir));
            pb.redirectErrorStream(true);
            Process process = pb.start();
            String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8).trim();
            int exitCode = process.waitFor();
            if (exitCode != 0) {
                throw new IllegalStateException("Failed to start Flower client for " + h.getHospitalCode() + ": " + output);
            }
            refreshLiveStatus(h);
            return Map.of(
                    "status", "ONLINE",
                    "hospitalCode", h.getHospitalCode(),
                    "clientPort", h.getClientPort(),
                    "clientPid", h.getClientPid() != null ? h.getClientPid() : 0,
                    "localSampleCount", h.getLocalSampleCount()
            );
        } catch (Exception e) {
            throw new IllegalStateException("Could not start hospital client process: " + e.getMessage(), e);
        }
    }

    public Map<String, Object> stopHospitalClientNode(Long id) {
        Hospital h = getById(id);
        try {
            ProcessBuilder pb = new ProcessBuilder(
                    pythonExecutable,
                    clientManagerScript,
                    "stop",
                    "--hospital-code", h.getHospitalCode()
            );
            pb.directory(new File(workingDir));
            pb.redirectErrorStream(true);
            Process process = pb.start();
            process.waitFor();
            h.setSelectedForRound(false);
            hospitalRepository.save(h);
            refreshLiveStatus(h);
            return Map.of("status", "OFFLINE", "hospitalCode", h.getHospitalCode());
        } catch (Exception e) {
            throw new IllegalStateException("Could not stop hospital client process: " + e.getMessage(), e);
        }
    }

    public Hospital getById(Long id) {
        return hospitalRepository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Hospital not found with ID: " + id));
    }
}
