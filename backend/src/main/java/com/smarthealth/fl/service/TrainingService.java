package com.smarthealth.fl.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smarthealth.fl.dto.StartTrainingRequest;
import com.smarthealth.fl.entity.Hospital;
import com.smarthealth.fl.entity.RoundParticipation;
import com.smarthealth.fl.entity.TrainingRound;
import com.smarthealth.fl.repository.HospitalRepository;
import com.smarthealth.fl.repository.RoundParticipationRepository;
import com.smarthealth.fl.repository.TrainingRoundRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

@Service
public class TrainingService {

    private final HospitalRepository hospitalRepository;
    private final TrainingRoundRepository trainingRoundRepository;
    private final RoundParticipationRepository participationRepository;
    private final HospitalService hospitalService;
    private final ObjectMapper objectMapper = new ObjectMapper();

    @Value("${fl.engine.python-executable:python}")
    private String pythonExecutable;

    @Value("${fl.engine.working-dir:..}")
    private String workingDir;

    @Value("${fl.engine.server-script:../fl_engine/fl_server.py}")
    private String flServerScript;

    public TrainingService(
            HospitalRepository hospitalRepository,
            TrainingRoundRepository trainingRoundRepository,
            RoundParticipationRepository participationRepository,
            HospitalService hospitalService
    ) {
        this.hospitalRepository = hospitalRepository;
        this.trainingRoundRepository = trainingRoundRepository;
        this.participationRepository = participationRepository;
        this.hospitalService = hospitalService;
    }

    @Transactional
    public TrainingRound startTrainingRound(StartTrainingRequest req) {
        List<Hospital> allHospitals = hospitalService.listAllWithLiveConnectionStatus();

        // Update selection if explicit list passed in request
        if (req.getSelectedHospitalCodes() != null && !req.getSelectedHospitalCodes().isEmpty()) {
            Set<String> requestedCodes = req.getSelectedHospitalCodes().stream()
                    .map(String::trim)
                    .map(String::toUpperCase)
                    .collect(Collectors.toSet());

            for (Hospital h : allHospitals) {
                if (requestedCodes.contains(h.getHospitalCode())) {
                    if (!"APPROVED".equals(h.getApprovalStatus())) {
                        throw new IllegalStateException(
                                "Hospital " + h.getHospitalCode() + " is not APPROVED (status=" + h.getApprovalStatus() + ") and cannot participate.");
                    }
                    if (!"ONLINE".equals(h.getConnectionStatus())) {
                        throw new IllegalStateException(
                                "Hospital " + h.getHospitalCode() + " Flower client is OFFLINE on port " + h.getClientPort() + " and cannot participate.");
                    }
                    h.setSelectedForRound(true);
                } else {
                    h.setSelectedForRound(false);
                }
                hospitalRepository.save(h);
            }
        }

        // Filter strictly to hospitals that are APPROVED + ONLINE + SELECTED
        List<Hospital> participating = new ArrayList<>();
        for (Hospital h : allHospitals) {
            if (h.isSelectedForRound()) {
                if (!"APPROVED".equals(h.getApprovalStatus())) {
                    throw new IllegalStateException("Hospital " + h.getHospitalCode() + " is not APPROVED.");
                }
                if (!"ONLINE".equals(h.getConnectionStatus())) {
                    throw new IllegalStateException("Hospital " + h.getHospitalCode() + " client is OFFLINE.");
                }
                participating.add(h);
            }
        }

        if (participating.isEmpty()) {
            throw new IllegalStateException("At least one APPROVED, ONLINE, and SELECTED hospital is required to start Federated Learning.");
        }

        int nextRoundNumber = trainingRoundRepository.findAllByOrderByRoundNumberDesc()
                .stream()
                .mapToInt(TrainingRound::getRoundNumber)
                .max()
                .orElse(0) + 1;

        TrainingRound round = new TrainingRound();
        round.setRoundNumber(nextRoundNumber);
        round.setStatus("IN_PROGRESS");
        round.setAggregationAlgorithm("FedAvg");
        round.setNumSubRounds(req.getNumSubRounds() != null ? req.getNumSubRounds() : 3);
        round.setLocalEpochs(req.getLocalEpochs() != null ? req.getLocalEpochs() : 2);
        round.setParticipatingCount(participating.size());
        round.setStartedAt(Instant.now());
        round = trainingRoundRepository.save(round);

        try {
            List<Map<String, Object>> selectedPayload = new ArrayList<>();
            for (Hospital h : participating) {
                Map<String, Object> item = new LinkedHashMap<>();
                item.put("hospitalCode", h.getHospitalCode());
                item.put("hospitalName", h.getHospitalName());
                item.put("approvalStatus", h.getApprovalStatus());
                item.put("selected", true);
                item.put("host", h.getClientHost());
                item.put("port", h.getClientPort());
                selectedPayload.add(item);
            }

            Map<String, Object> coordinatorConfig = new LinkedHashMap<>();
            coordinatorConfig.put("roundNumber", nextRoundNumber);
            coordinatorConfig.put("numSubRounds", round.getNumSubRounds());
            coordinatorConfig.put("localEpochs", round.getLocalEpochs());
            coordinatorConfig.put("cReg", req.getCReg() != null ? req.getCReg() : 1.0);
            coordinatorConfig.put("resetWeights", Boolean.TRUE.equals(req.getResetWeights()));
            coordinatorConfig.put("selectedHospitals", selectedPayload);

            String configJson = objectMapper.writeValueAsString(coordinatorConfig);

            ProcessBuilder pb = new ProcessBuilder(
                    pythonExecutable,
                    flServerScript,
                    "--config-json", configJson
            );
            pb.directory(new File(workingDir));
            pb.redirectErrorStream(true);
            Process process = pb.start();
            String stdout = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8).trim();
            int exitCode = process.waitFor();

            String lastLine = stdout.lines().reduce((first, second) -> second).orElse("{}");
            JsonNode resultNode = objectMapper.readTree(lastLine);

            if (exitCode != 0 || !"COMPLETED".equals(resultNode.path("status").asText())) {
                round.setStatus("FAILED");
                round.setCompletedAt(Instant.now());
                trainingRoundRepository.save(round);
                throw new IllegalStateException("Flower training coordinator failed: " + resultNode.path("error").asText(stdout));
            }

            JsonNode gm = resultNode.path("globalMetrics");
            round.setStatus("COMPLETED");
            round.setTotalSamples(resultNode.path("totalSamplesAggregated").asInt(0));
            round.setAccuracy(gm.path("accuracy").asDouble());
            round.setPrecisionScore(gm.path("precision").asDouble());
            round.setRecallScore(gm.path("recall").asDouble());
            round.setF1Score(gm.path("f1Score").asDouble());
            round.setLoss(gm.path("loss").asDouble());
            round.setTrueNegatives(gm.path("trueNegatives").asInt());
            round.setFalsePositives(gm.path("falsePositives").asInt());
            round.setFalseNegatives(gm.path("falseNegatives").asInt());
            round.setTruePositives(gm.path("truePositives").asInt());
            round.setDurationSeconds(resultNode.path("durationSeconds").asDouble());
            round.setModelWeightsJson(objectMapper.writeValueAsString(resultNode.path("modelWeights")));
            round.setCompletedAt(Instant.now());
            round = trainingRoundRepository.save(round);

            List<String> codes = new ArrayList<>();
            Map<String, Hospital> hospByCode = participating.stream()
                    .collect(Collectors.toMap(Hospital::getHospitalCode, h -> h));

            for (JsonNode hd : resultNode.path("hospitalDetails")) {
                String code = hd.path("hospitalCode").asText();
                codes.add(code);
                Hospital h = hospByCode.get(code);
                RoundParticipation rp = new RoundParticipation();
                rp.setRoundId(round.getId());
                rp.setRoundNumber(round.getRoundNumber());
                rp.setHospitalId(h != null ? h.getId() : 0L);
                rp.setHospitalCode(code);
                rp.setHospitalName(h != null ? h.getHospitalName() : code);
                rp.setLocalSamples(hd.path("localSamples").asInt());
                rp.setLocalAccuracy(hd.path("localAccuracy").asDouble());
                rp.setLocalPrecision(hd.path("localPrecision").asDouble());
                rp.setLocalRecall(hd.path("localRecall").asDouble());
                rp.setLocalF1(hd.path("localF1").asDouble());
                rp.setLocalLoss(hd.path("localLoss").asDouble());
                rp.setParticipatedAt(Instant.now());
                participationRepository.save(rp);
            }
            round.setParticipatingHospitals(codes);
            return round;

        } catch (Exception e) {
            round.setStatus("FAILED");
            round.setCompletedAt(Instant.now());
            trainingRoundRepository.save(round);
            throw new IllegalStateException(e.getMessage(), e);
        }
    }

    public List<TrainingRound> listRounds() {
        List<TrainingRound> rounds = trainingRoundRepository.findAllByOrderByRoundNumberDesc();
        for (TrainingRound r : rounds) {
            List<String> codes = participationRepository.findByRoundNumberOrderByHospitalCodeAsc(r.getRoundNumber())
                    .stream()
                    .map(RoundParticipation::getHospitalCode)
                    .collect(Collectors.toList());
            r.setParticipatingHospitals(codes);
        }
        return rounds;
    }

    public List<RoundParticipation> listAllParticipations() {
        return participationRepository.findAllByOrderByRoundNumberDescHospitalCodeAsc();
    }
}
