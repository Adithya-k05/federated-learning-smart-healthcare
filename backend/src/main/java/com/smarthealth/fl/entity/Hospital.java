package com.smarthealth.fl.entity;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "hospitals")
public class Hospital {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "hospital_code", nullable = false, unique = true, length = 32)
    private String hospitalCode;

    @Column(name = "hospital_name", nullable = false, length = 150)
    private String hospitalName;

    @Column(nullable = false, length = 150)
    private String location;

    @Column(name = "contact_email", nullable = false, length = 120)
    private String contactEmail;

    @Column(name = "client_host", nullable = false, length = 64)
    private String clientHost = "127.0.0.1";

    @Column(name = "client_port", nullable = false, unique = true)
    private Integer clientPort;

    @Column(name = "dataset_path", nullable = false)
    private String datasetPath;

    @Column(name = "local_sample_count", nullable = false)
    private Integer localSampleCount = 0;

    @Column(name = "approval_status", nullable = false, length = 32)
    private String approvalStatus = "PENDING"; // PENDING, APPROVED, REJECTED, SUSPENDED

    @Column(name = "selected_for_round", nullable = false)
    private boolean selectedForRound = false;

    @Column(name = "registered_at", nullable = false)
    private Instant registeredAt = Instant.now();

    @Column(name = "approved_at")
    private Instant approvedAt;

    @Transient
    private String connectionStatus = "OFFLINE";

    @Transient
    private Integer clientPid;

    public Hospital() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getHospitalCode() { return hospitalCode; }
    public void setHospitalCode(String hospitalCode) { this.hospitalCode = hospitalCode; }
    public String getHospitalName() { return hospitalName; }
    public void setHospitalName(String hospitalName) { this.hospitalName = hospitalName; }
    public String getLocation() { return location; }
    public void setLocation(String location) { this.location = location; }
    public String getContactEmail() { return contactEmail; }
    public void setContactEmail(String contactEmail) { this.contactEmail = contactEmail; }
    public String getClientHost() { return clientHost; }
    public void setClientHost(String clientHost) { this.clientHost = clientHost; }
    public Integer getClientPort() { return clientPort; }
    public void setClientPort(Integer clientPort) { this.clientPort = clientPort; }
    public String getDatasetPath() { return datasetPath; }
    public void setDatasetPath(String datasetPath) { this.datasetPath = datasetPath; }
    public Integer getLocalSampleCount() { return localSampleCount; }
    public void setLocalSampleCount(Integer localSampleCount) { this.localSampleCount = localSampleCount; }
    public String getApprovalStatus() { return approvalStatus; }
    public void setApprovalStatus(String approvalStatus) { this.approvalStatus = approvalStatus; }
    public boolean isSelectedForRound() { return selectedForRound; }
    public void setSelectedForRound(boolean selectedForRound) { this.selectedForRound = selectedForRound; }
    public Instant getRegisteredAt() { return registeredAt; }
    public void setRegisteredAt(Instant registeredAt) { this.registeredAt = registeredAt; }
    public Instant getApprovedAt() { return approvedAt; }
    public void setApprovedAt(Instant approvedAt) { this.approvedAt = approvedAt; }
    public String getConnectionStatus() { return connectionStatus; }
    public void setConnectionStatus(String connectionStatus) { this.connectionStatus = connectionStatus; }
    public Integer getClientPid() { return clientPid; }
    public void setClientPid(Integer clientPid) { this.clientPid = clientPid; }
}
