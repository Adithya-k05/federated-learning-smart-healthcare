package com.smarthealth.fl.entity;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "training_rounds")
public class TrainingRound {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "round_number", nullable = false, unique = true)
    private Integer roundNumber;

    @Column(nullable = false, length = 32)
    private String status;

    @Column(name = "aggregation_algorithm", nullable = false, length = 32)
    private String aggregationAlgorithm = "FedAvg";

    @Column(name = "num_sub_rounds", nullable = false)
    private Integer numSubRounds = 3;

    @Column(name = "local_epochs", nullable = false)
    private Integer localEpochs = 2;

    @Column(name = "participating_count", nullable = false)
    private Integer participatingCount = 0;

    @Column(name = "total_samples", nullable = false)
    private Integer totalSamples = 0;

    private Double accuracy;

    @Column(name = "precision_score")
    private Double precisionScore;

    @Column(name = "recall_score")
    private Double recallScore;

    @Column(name = "f1_score")
    private Double f1Score;

    private Double loss;

    @Column(name = "true_negatives")
    private Integer trueNegatives;

    @Column(name = "false_positives")
    private Integer falsePositives;

    @Column(name = "false_negatives")
    private Integer falseNegatives;

    @Column(name = "true_positives")
    private Integer truePositives;

    @Column(name = "duration_seconds")
    private Double durationSeconds;

    @Column(name = "model_weights_json", columnDefinition = "TEXT")
    private String modelWeightsJson;

    @Column(name = "started_at", nullable = false)
    private Instant startedAt = Instant.now();

    @Column(name = "completed_at")
    private Instant completedAt;

    @Transient
    private List<String> participatingHospitals = new ArrayList<>();

    public TrainingRound() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public Integer getRoundNumber() { return roundNumber; }
    public void setRoundNumber(Integer roundNumber) { this.roundNumber = roundNumber; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public String getAggregationAlgorithm() { return aggregationAlgorithm; }
    public void setAggregationAlgorithm(String aggregationAlgorithm) { this.aggregationAlgorithm = aggregationAlgorithm; }
    public Integer getNumSubRounds() { return numSubRounds; }
    public void setNumSubRounds(Integer numSubRounds) { this.numSubRounds = numSubRounds; }
    public Integer getLocalEpochs() { return localEpochs; }
    public void setLocalEpochs(Integer localEpochs) { this.localEpochs = localEpochs; }
    public Integer getParticipatingCount() { return participatingCount; }
    public void setParticipatingCount(Integer participatingCount) { this.participatingCount = participatingCount; }
    public Integer getTotalSamples() { return totalSamples; }
    public void setTotalSamples(Integer totalSamples) { this.totalSamples = totalSamples; }
    public Double getAccuracy() { return accuracy; }
    public void setAccuracy(Double accuracy) { this.accuracy = accuracy; }
    public Double getPrecisionScore() { return precisionScore; }
    public void setPrecisionScore(Double precisionScore) { this.precisionScore = precisionScore; }
    public Double getRecallScore() { return recallScore; }
    public void setRecallScore(Double recallScore) { this.recallScore = recallScore; }
    public Double getF1Score() { return f1Score; }
    public void setF1Score(Double f1Score) { this.f1Score = f1Score; }
    public Double getLoss() { return loss; }
    public void setLoss(Double loss) { this.loss = loss; }
    public Integer getTrueNegatives() { return trueNegatives; }
    public void setTrueNegatives(Integer trueNegatives) { this.trueNegatives = trueNegatives; }
    public Integer getFalsePositives() { return falsePositives; }
    public void setFalsePositives(Integer falsePositives) { this.falsePositives = falsePositives; }
    public Integer getFalseNegatives() { return falseNegatives; }
    public void setFalseNegatives(Integer falseNegatives) { this.falseNegatives = falseNegatives; }
    public Integer getTruePositives() { return truePositives; }
    public void setTruePositives(Integer truePositives) { this.truePositives = truePositives; }
    public Double getDurationSeconds() { return durationSeconds; }
    public void setDurationSeconds(Double durationSeconds) { this.durationSeconds = durationSeconds; }
    public String getModelWeightsJson() { return modelWeightsJson; }
    public void setModelWeightsJson(String modelWeightsJson) { this.modelWeightsJson = modelWeightsJson; }
    public Instant getStartedAt() { return startedAt; }
    public void setStartedAt(Instant startedAt) { this.startedAt = startedAt; }
    public Instant getCompletedAt() { return completedAt; }
    public void setCompletedAt(Instant completedAt) { this.completedAt = completedAt; }
    public List<String> getParticipatingHospitals() { return participatingHospitals; }
    public void setParticipatingHospitals(List<String> participatingHospitals) { this.participatingHospitals = participatingHospitals; }
}
