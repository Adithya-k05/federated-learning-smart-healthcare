package com.smarthealth.fl.repository;

import com.smarthealth.fl.entity.PredictionRecord;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;

public interface PredictionRecordRepository extends JpaRepository<PredictionRecord, Long> {
    List<PredictionRecord> findTop20ByOrderByCreatedAtDesc();
}
