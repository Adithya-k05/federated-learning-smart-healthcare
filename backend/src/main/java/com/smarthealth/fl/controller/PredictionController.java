package com.smarthealth.fl.controller;

import com.smarthealth.fl.dto.PredictionRequest;
import com.smarthealth.fl.entity.PredictionRecord;
import com.smarthealth.fl.service.PredictionService;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/prediction")
public class PredictionController {

    private final PredictionService predictionService;

    public PredictionController(PredictionService predictionService) {
        this.predictionService = predictionService;
    }

    @PostMapping
    public ResponseEntity<Map<String, Object>> predict(@Valid @RequestBody PredictionRequest req) {
        return ResponseEntity.ok(predictionService.predictDiabetes(req));
    }

    @GetMapping("/history")
    public ResponseEntity<List<PredictionRecord>> history() {
        return ResponseEntity.ok(predictionService.listRecentPredictions());
    }
}
