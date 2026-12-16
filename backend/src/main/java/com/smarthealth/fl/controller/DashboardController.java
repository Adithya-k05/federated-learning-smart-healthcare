package com.smarthealth.fl.controller;

import com.smarthealth.fl.entity.Hospital;
import com.smarthealth.fl.entity.TrainingRound;
import com.smarthealth.fl.service.HospitalService;
import com.smarthealth.fl.service.TrainingService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/dashboard")
public class DashboardController {

    private final HospitalService hospitalService;
    private final TrainingService trainingService;

    public DashboardController(HospitalService hospitalService, TrainingService trainingService) {
        this.hospitalService = hospitalService;
        this.trainingService = trainingService;
    }

    @GetMapping("/summary")
    public ResponseEntity<?> getSummary() {
        List<Hospital> hospitals = hospitalService.listAllWithLiveConnectionStatus();
        List<TrainingRound> rounds = trainingService.listRounds();

        long totalHospitals = hospitals.size();
        long approvedHospitals = hospitals.stream().filter(h -> "APPROVED".equals(h.getApprovalStatus())).count();
        long pendingHospitals = hospitals.stream().filter(h -> "PENDING".equals(h.getApprovalStatus())).count();
        long suspendedHospitals = hospitals.stream().filter(h -> "SUSPENDED".equals(h.getApprovalStatus())).count();
        long onlineHospitals = hospitals.stream().filter(h -> "ONLINE".equals(h.getConnectionStatus())).count();
        long selectedHospitals = hospitals.stream().filter(Hospital::isSelectedForRound).count();

        TrainingRound latestCompleted = rounds.stream()
                .filter(r -> "COMPLETED".equals(r.getStatus()))
                .findFirst()
                .orElse(null);

        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("totalHospitals", totalHospitals);
        summary.put("approvedHospitals", approvedHospitals);
        summary.put("pendingHospitals", pendingHospitals);
        summary.put("suspendedHospitals", suspendedHospitals);
        summary.put("onlineHospitals", onlineHospitals);
        summary.put("selectedHospitals", selectedHospitals);
        summary.put("currentTrainingRound", latestCompleted != null ? latestCompleted.getRoundNumber() : 0);
        summary.put("totalCompletedRounds", rounds.stream().filter(r -> "COMPLETED".equals(r.getStatus())).count());
        summary.put("latestGlobalMetrics", latestCompleted);
        summary.put("hospitals", hospitals);
        return ResponseEntity.ok(summary);
    }
}
