package com.smarthealth.fl.entity;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "prediction_records")
public class PredictionRecord {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "patient_identifier", length = 64)
    private String patientIdentifier;

    @Column(nullable = false)
    private Double pregnancies;

    @Column(nullable = false)
    private Double glucose;

    @Column(name = "blood_pressure", nullable = false)
    private Double bloodPressure;

    @Column(name = "skin_thickness", nullable = false)
    private Double skinThickness;

    @Column(nullable = false)
    private Double insulin;

    @Column(nullable = false)
    private Double bmi;

    @Column(name = "diabetes_pedigree_function", nullable = false)
    private Double diabetesPedigreeFunction;

    @Column(nullable = false)
    private Double age;

    @Column(name = "predicted_outcome", nullable = false)
    private Integer predictedOutcome;

    @Column(name = "prediction_label", nullable = false, length = 64)
    private String predictionLabel;

    @Column(nullable = false)
    private Double probability;

    @Column(name = "risk_level", nullable = false, length = 64)
    private String riskLevel;

    @Column(name = "model_round_number", nullable = false)
    private Integer modelRoundNumber;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt = Instant.now();

    public PredictionRecord() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getPatientIdentifier() { return patientIdentifier; }
    public void setPatientIdentifier(String patientIdentifier) { this.patientIdentifier = patientIdentifier; }
    public Double getPregnancies() { return pregnancies; }
    public void setPregnancies(Double pregnancies) { this.pregnancies = pregnancies; }
    public Double getGlucose() { return glucose; }
    public void setGlucose(Double glucose) { this.glucose = glucose; }
    public Double getBloodPressure() { return bloodPressure; }
    public void setBloodPressure(Double bloodPressure) { this.bloodPressure = bloodPressure; }
    public Double getSkinThickness() { return skinThickness; }
    public void setSkinThickness(Double skinThickness) { this.skinThickness = skinThickness; }
    public Double getInsulin() { return insulin; }
    public void setInsulin(Double insulin) { this.insulin = insulin; }
    public Double getBmi() { return bmi; }
    public void setBmi(Double bmi) { this.bmi = bmi; }
    public Double getDiabetesPedigreeFunction() { return diabetesPedigreeFunction; }
    public void setDiabetesPedigreeFunction(Double diabetesPedigreeFunction) { this.diabetesPedigreeFunction = diabetesPedigreeFunction; }
    public Double getAge() { return age; }
    public void setAge(Double age) { this.age = age; }
    public Integer getPredictedOutcome() { return predictedOutcome; }
    public void setPredictedOutcome(Integer predictedOutcome) { this.predictedOutcome = predictedOutcome; }
    public String getPredictionLabel() { return predictionLabel; }
    public void setPredictionLabel(String predictionLabel) { this.predictionLabel = predictionLabel; }
    public Double getProbability() { return probability; }
    public void setProbability(Double probability) { this.probability = probability; }
    public String getRiskLevel() { return riskLevel; }
    public void setRiskLevel(String riskLevel) { this.riskLevel = riskLevel; }
    public Integer getModelRoundNumber() { return modelRoundNumber; }
    public void setModelRoundNumber(Integer modelRoundNumber) { this.modelRoundNumber = modelRoundNumber; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
}
