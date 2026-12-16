package com.smarthealth.fl.repository;

import com.smarthealth.fl.entity.TrainingRound;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.Optional;

public interface TrainingRoundRepository extends JpaRepository<TrainingRound, Long> {
    List<TrainingRound> findAllByOrderByRoundNumberDesc();
    List<TrainingRound> findAllByOrderByRoundNumberAsc();
    Optional<TrainingRound> findTopByStatusOrderByRoundNumberDesc(String status);
}
