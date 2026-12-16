package com.smarthealth.fl.repository;

import com.smarthealth.fl.entity.Hospital;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.Optional;

public interface HospitalRepository extends JpaRepository<Hospital, Long> {
    Optional<Hospital> findByHospitalCode(String hospitalCode);
    Optional<Hospital> findByClientPort(Integer clientPort);
    List<Hospital> findAllByOrderByIdAsc();
}
