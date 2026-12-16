package com.smarthealth.fl.dto;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

public class PredictionRequest {
    private String patientIdentifier = "PT-ANON";

    @NotNull @Min(0) @Max(25)
    private Double pregnancies;

    @NotNull @Min(0) @Max(350)
    private Double glucose;

    @NotNull @Min(0) @Max(250)
    private Double bloodPressure;

    @NotNull @Min(0) @Max(120)
    private Double skinThickness;

    @NotNull @Min(0) @Max(1000)
    private Double insulin;

    @NotNull @Min(0) @Max(90)
    private Double bmi;

    @NotNull @Min(0) @Max(5)
    private Double diabetesPedigreeFunction;

    @NotNull @Min(1) @Max(120)
    private Double age;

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
}
