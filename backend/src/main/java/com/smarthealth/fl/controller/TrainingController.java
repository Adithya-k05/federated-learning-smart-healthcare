package com.smarthealth.fl.controller;

import com.smarthealth.fl.dto.StartTrainingRequest;
import com.smarthealth.fl.entity.TrainingRound;
import com.smarthealth.fl.service.TrainingService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/training")
public class TrainingController {

    private final TrainingService trainingService;

    public TrainingController(TrainingService trainingService) {
        this.trainingService = trainingService;
    }

    @GetMapping("/rounds")
    public ResponseEntity<List<TrainingRound>> listRounds() {
        return ResponseEntity.ok(trainingService.listRounds());
    }

    @PostMapping("/start")
    public ResponseEntity<TrainingRound> startRound(@RequestBody(required = false) StartTrainingRequest req) {
        if (req == null) {
            req = new StartTrainingRequest();
        }
        return ResponseEntity.ok(trainingService.startTrainingRound(req));
    }
}
