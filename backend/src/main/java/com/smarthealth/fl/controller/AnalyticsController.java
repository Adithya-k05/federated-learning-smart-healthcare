package com.smarthealth.fl.controller;

import com.smarthealth.fl.entity.RoundParticipation;
import com.smarthealth.fl.entity.TrainingRound;
import com.smarthealth.fl.service.TrainingService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/analytics")
public class AnalyticsController {

    private final TrainingService trainingService;

    public AnalyticsController(TrainingService trainingService) {
        this.trainingService = trainingService;
    }

    @GetMapping
    public ResponseEntity<?> getAnalytics() {
        List<TrainingRound> rounds = trainingService.listRounds();
        List<RoundParticipation> participations = trainingService.listAllParticipations();

        TrainingRound latest = rounds.stream()
                .filter(r -> "COMPLETED".equals(r.getStatus()))
                .findFirst()
                .orElse(null);

        Map<String, Object> data = new LinkedHashMap<>();
        data.put("latestRound", latest);
        data.put("trainingHistory", rounds);
        data.put("participationHistory", participations);
        return ResponseEntity.ok(data);
    }
}
