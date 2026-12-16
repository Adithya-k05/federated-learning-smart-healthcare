package com.smarthealth.fl.config;

import com.smarthealth.fl.entity.Hospital;
import com.smarthealth.fl.entity.User;
import com.smarthealth.fl.repository.HospitalRepository;
import com.smarthealth.fl.repository.UserRepository;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.crypto.password.PasswordEncoder;

import java.time.Instant;

@Configuration
public class DataInitializer {

    @Bean
    public CommandLineRunner initInitialData(
            UserRepository userRepository,
            HospitalRepository hospitalRepository,
            PasswordEncoder passwordEncoder
    ) {
        return args -> {
            if (userRepository.findByUsername("admin").isEmpty()) {
                User admin = new User(
                        "admin",
                        passwordEncoder.encode("admin123"),
                        "Chief Medical FL Administrator",
                        "ROLE_ADMIN"
                );
                userRepository.save(admin);
            }

            seedHospital(hospitalRepository, "HOSP-A", "Hospital A (Apollo Metro General)",
                    "Chennai, Tamil Nadu", "fl-node-a@apollometro.org", 9091,
                    "data/hospitals/hospital_a.csv", 153, "APPROVED", true);

            seedHospital(hospitalRepository, "HOSP-B", "Hospital B (Fortis Regional Care)",
                    "Bengaluru, Karnataka", "fl-node-b@fortisregional.org", 9092,
                    "data/hospitals/hospital_b.csv", 154, "APPROVED", true);

            seedHospital(hospitalRepository, "HOSP-C", "Hospital C (AIIMS Community Health)",
                    "Hyderabad, Telangana", "fl-node-c@aiimscommunity.org", 9093,
                    "data/hospitals/hospital_c.csv", 153, "APPROVED", true);
        };
    }

    private void seedHospital(
            HospitalRepository repo,
            String code,
            String name,
            String location,
            String email,
            int port,
            String datasetPath,
            int sampleCount,
            String approvalStatus,
            boolean selected
    ) {
        if (repo.findByHospitalCode(code).isEmpty()) {
            Hospital h = new Hospital();
            h.setHospitalCode(code);
            h.setHospitalName(name);
            h.setLocation(location);
            h.setContactEmail(email);
            h.setClientHost("127.0.0.1");
            h.setClientPort(port);
            h.setDatasetPath(datasetPath);
            h.setLocalSampleCount(sampleCount);
            h.setApprovalStatus(approvalStatus);
            h.setSelectedForRound(selected);
            if ("APPROVED".equals(approvalStatus)) {
                h.setApprovedAt(Instant.now());
            }
            repo.save(h);
        }
    }
}
