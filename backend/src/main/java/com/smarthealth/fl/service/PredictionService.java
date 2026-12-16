package com.smarthealth.fl.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smarthealth.fl.dto.PredictionRequest;
import com.smarthealth.fl.entity.PredictionRecord;
import com.smarthealth.fl.repository.PredictionRecordRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
public class PredictionService {

    private final PredictionRecordRepository predictionRecordRepository;
    private final ObjectMapper objectMapper = new ObjectMapper();

    @Value("${fl.engine.python-executable:python}")
    private String pythonExecutable;

    @Value("${fl.engine.working-dir:..}")
    private String workingDir;

    @Value("${fl.engine.predict-script:../fl_engine/predict.py}")
    private String predictScript;

    public PredictionService(PredictionRecordRepository predictionRecordRepository) {
        this.predictionRecordRepository = predictionRecordRepository;
    }

    @Transactional
    public Map<String, Object> predictDiabetes(PredictionRequest req) {
        try {
            Map<String, Object> features = new LinkedHashMap<>();
            features.put("Pregnancies", req.getPregnancies());
            features.put("Glucose", req.getGlucose());
            features.put("BloodPressure", req.getBloodPressure());
            features.put("SkinThickness", req.getSkinThickness());
            features.put("Insulin", req.getInsulin());
            features.put("BMI", req.getBmi());
            features.put("DiabetesPedigreeFunction", req.getDiabetesPedigreeFunction());
            features.put("Age", req.getAge());

            String featuresJson = objectMapper.writeValueAsString(features);

            ProcessBuilder pb = new ProcessBuilder(
                    pythonExecutable,
                    predictScript,
                    "--features-json", featuresJson
            );
            pb.directory(new File(workingDir));
            pb.redirectErrorStream(true);
            Process process = pb.start();
            String stdout = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8).trim();
            int exitCode = process.waitFor();

            String lastLine = stdout.lines().reduce((first, second) -> second).orElse("{}");
            JsonNode res = objectMapper.readTree(lastLine);

            if (exitCode != 0 || "ERROR".equals(res.path("status").asText())) {
                throw new IllegalStateException(res.path("error").asText("Global model prediction failed."));
            }

            PredictionRecord record = new PredictionRecord();
            record.setPatientIdentifier(req.getPatientIdentifier() != null ? req.getPatientIdentifier() : "PT-ANON");
            record.setPregnancies(req.getPregnancies());
            record.setGlucose(req.getGlucose());
            record.setBloodPressure(req.getBloodPressure());
            record.setSkinThickness(req.getSkinThickness());
            record.setInsulin(req.getInsulin());
            record.setBmi(req.getBmi());
            record.setDiabetesPedigreeFunction(req.getDiabetesPedigreeFunction());
            record.setAge(req.getAge());
            record.setPredictedOutcome(res.path("prediction").asInt());
            record.setPredictionLabel(res.path("predictionLabel").asText());
            record.setProbability(res.path("probability").asDouble());
            record.setRiskLevel(res.path("riskLevel").asText());
            record.setModelRoundNumber(res.path("modelRoundNumber").asInt(1));
            record.setCreatedAt(Instant.now());
            predictionRecordRepository.save(record);

            @SuppressWarnings("unchecked")
            Map<String, Object> responseMap = objectMapper.convertValue(res, Map.class);
            responseMap.put("recordId", record.getId());
            responseMap.put("patientIdentifier", record.getPatientIdentifier());
            responseMap.put("timestamp", record.getCreatedAt().toString());
            return responseMap;
        } catch (Exception e) {
            throw new IllegalStateException(e.getMessage(), e);
        }
    }

    public List<PredictionRecord> listRecentPredictions() {
        return predictionRecordRepository.findTop20ByOrderByCreatedAtDesc();
    }
}
