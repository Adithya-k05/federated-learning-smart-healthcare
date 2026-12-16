package com.smarthealth.fl.repository;

import com.smarthealth.fl.entity.RoundParticipation;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;

public interface RoundParticipationRepository extends JpaRepository<RoundParticipation, Long> {
    List<RoundParticipation> findByRoundNumberOrderByHospitalCodeAsc(Integer roundNumber);
    List<RoundParticipation> findByHospitalCodeOrderByRoundNumberDesc(String hospitalCode);
    List<RoundParticipation> findAllByOrderByRoundNumberDescHospitalCodeAsc();
}
