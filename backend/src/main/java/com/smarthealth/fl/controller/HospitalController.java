package com.smarthealth.fl.controller;

import com.smarthealth.fl.dto.HospitalRegistrationRequest;
import com.smarthealth.fl.entity.Hospital;
import com.smarthealth.fl.service.HospitalService;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/hospitals")
public class HospitalController {

    private final HospitalService hospitalService;

    public HospitalController(HospitalService hospitalService) {
        this.hospitalService = hospitalService;
    }

    @GetMapping
    public ResponseEntity<List<Hospital>> listHospitals() {
        return ResponseEntity.ok(hospitalService.listAllWithLiveConnectionStatus());
    }

    @PostMapping("/register")
    public ResponseEntity<Hospital> registerHospital(@Valid @RequestBody HospitalRegistrationRequest req) {
        return ResponseEntity.ok(hospitalService.registerHospital(req));
    }

    @PostMapping("/{id}/approve")
    public ResponseEntity<Hospital> approveHospital(@PathVariable Long id) {
        return ResponseEntity.ok(hospitalService.approveHospital(id));
    }

    @PostMapping("/{id}/reject")
    public ResponseEntity<Hospital> rejectHospital(@PathVariable Long id) {
        return ResponseEntity.ok(hospitalService.rejectHospital(id));
    }

    @PostMapping("/{id}/suspend")
    public ResponseEntity<Hospital> suspendHospital(@PathVariable Long id) {
        return ResponseEntity.ok(hospitalService.suspendHospital(id));
    }

    @PostMapping("/{id}/select")
    public ResponseEntity<Hospital> updateSelection(
            @PathVariable Long id,
            @RequestBody Map<String, Boolean> body
    ) {
        boolean selected = Boolean.TRUE.equals(body.get("selected"));
        return ResponseEntity.ok(hospitalService.updateSelection(id, selected));
    }

    @PostMapping("/{id}/start-client")
    public ResponseEntity<?> startClient(@PathVariable Long id) {
        return ResponseEntity.ok(hospitalService.startHospitalClientNode(id));
    }

    @PostMapping("/{id}/stop-client")
    public ResponseEntity<?> stopClient(@PathVariable Long id) {
        return ResponseEntity.ok(hospitalService.stopHospitalClientNode(id));
    }
}
