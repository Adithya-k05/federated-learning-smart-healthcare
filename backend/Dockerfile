FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /workspace
RUN apt-get update && apt-get install -y maven && rm -rf /var/lib/apt/lists/*
COPY backend/pom.xml ./pom.xml
COPY backend/src ./src
RUN mvn clean package -DskipTests

FROM eclipse-temurin:21-jre-jammy
WORKDIR /app
RUN apt-get update && apt-get install -y python3 python3-pip && rm -rf /var/lib/apt/lists/*
COPY fl_engine /app/fl_engine
COPY data /app/data
COPY frontend /app/frontend
RUN pip3 install --no-cache-dir -r /app/fl_engine/requirements.txt
COPY --from=build /workspace/target/federated-healthcare-backend-1.0.0.jar /app/app.jar
ENV PYTHON_EXECUTABLE=python3
ENV FL_WORKING_DIR=/app
ENV FL_SERVER_SCRIPT=/app/fl_engine/fl_server.py
ENV FL_PREDICT_SCRIPT=/app/fl_engine/predict.py
ENV FL_CLIENT_MANAGER_SCRIPT=/app/fl_engine/client_manager.py
EXPOSE 8080 9091 9092 9093 9094
CMD ["sh", "-c", "python3 /app/fl_engine/prepare_data.py && python3 /app/fl_engine/client_manager.py start-initial && java -jar /app/app.jar"]
