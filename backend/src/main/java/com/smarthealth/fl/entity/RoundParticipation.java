package com.smarthealth.fl.entity;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "round_participations")
public class RoundParticipation {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "round_id", nullable = false)
    private Long roundId;

    @Column(name = "round_number", nullable = false)
    private Integer roundNumber;

    @Column(name = "hospital_id", nullable = false)
    private Long hospitalId;

    @Column(name = "hospital_code", nullable = false, length = 32)
    private String hospitalCode;

    @Column(name = "hospital_name", nullable = false, length = 150)
    private String hospitalName;

    @Column(name = "local_samples", nullable = false)
    private Integer localSamples;

    @Column(name = "local_accuracy")
    private Double localAccuracy;

    @Column(name = "local_precision")
    private Double localPrecision;

    @Column(name = "local_recall")
    private Double localRecall;

    @Column(name = "local_f1")
    private Double localF1;

    @Column(name = "local_loss")
    private Double localLoss;

    @Column(name = "participated_at", nullable = false)
    private Instant participatedAt = Instant.now();

    public RoundParticipation() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public Long getRoundId() { return roundId; }
    public void setRoundId(Long roundId) { this.roundId = roundId; }
    public Integer getRoundNumber() { return roundNumber; }
    public void setRoundNumber(Integer roundNumber) { this.roundNumber = roundNumber; }
    public Long getHospitalId() { return hospitalId; }
    public void setHospitalId(Long hospitalId) { this.hospitalId = hospitalId; }
    public String getHospitalCode() { return hospitalCode; }
    public void setHospitalCode(String hospitalCode) { this.hospitalCode = hospitalCode; }
    public String getHospitalName() { return hospitalName; }
    public void setHospitalName(String hospitalName) { this.hospitalName = hospitalName; }
    public Integer getLocalSamples() { return localSamples; }
    public void setLocalSamples(Integer localSamples) { this.localSamples = localSamples; }
    public Double getLocalAccuracy() { return localAccuracy; }
    public void setLocalAccuracy(Double localAccuracy) { this.localAccuracy = localAccuracy; }
    public Double getLocalPrecision() { return localPrecision; }
    public void setLocalPrecision(Double localPrecision) { this.localPrecision = localPrecision; }
    public Double getLocalRecall() { return localRecall; }
    public void setLocalRecall(Double localRecall) { this.localRecall = localRecall; }
    public Double getLocalF1() { return localF1; }
    public void setLocalF1(Double localF1) { this.localF1 = localF1; }
    public Double getLocalLoss() { return localLoss; }
    public void setLocalLoss(Double localLoss) { this.localLoss = localLoss; }
    public Instant getParticipatedAt() { return participatedAt; }
    public void setParticipatedAt(Instant participatedAt) { this.participatedAt = participatedAt; }
}
