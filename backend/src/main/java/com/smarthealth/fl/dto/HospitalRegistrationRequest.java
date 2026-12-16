package com.smarthealth.fl.dto;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public class HospitalRegistrationRequest {
    @NotBlank(message = "Hospital code is required (e.g. HOSP-D)")
    private String hospitalCode;

    @NotBlank(message = "Hospital name is required")
    private String hospitalName;

    @NotBlank(message = "Location is required")
    private String location;

    @NotBlank(message = "Contact email is required")
    @Email(message = "Valid contact email is required")
    private String contactEmail;

    private String clientHost = "127.0.0.1";

    @NotNull(message = "Client port is required")
    @Min(value = 1024, message = "Port must be >= 1024")
    @Max(value = 65535, message = "Port must be <= 65535")
    private Integer clientPort;

    @NotBlank(message = "Local dataset path is required")
    private String datasetPath;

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
}
