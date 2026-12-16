package com.smarthealth.fl.dto;

import java.util.List;

public class StartTrainingRequest {
    private List<String> selectedHospitalCodes;
    private Integer numSubRounds = 3;
    private Integer localEpochs = 2;
    private Double cReg = 1.0;
    private Boolean resetWeights = false;

    public List<String> getSelectedHospitalCodes() { return selectedHospitalCodes; }
    public void setSelectedHospitalCodes(List<String> selectedHospitalCodes) { this.selectedHospitalCodes = selectedHospitalCodes; }
    public Integer getNumSubRounds() { return numSubRounds; }
    public void setNumSubRounds(Integer numSubRounds) { this.numSubRounds = numSubRounds; }
    public Integer getLocalEpochs() { return localEpochs; }
    public void setLocalEpochs(Integer localEpochs) { this.localEpochs = localEpochs; }
    public Double getCReg() { return cReg; }
    public void setCReg(Double cReg) { this.cReg = cReg; }
    public Boolean getResetWeights() { return resetWeights; }
    public void setResetWeights(Boolean resetWeights) { this.resetWeights = resetWeights; }
}
