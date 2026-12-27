FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /build
COPY pom.xml ./
COPY src ./src
COPY docker/Healthcheck.java ./docker/Healthcheck.java
RUN --mount=type=cache,id=olivesmart-maven,target=/root/.m2,sharing=locked mvn -B -ntp verify && javac -d /build/healthcheck docker/Healthcheck.java

FROM eclipse-temurin:21-jre
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home app \
    && mkdir -p /app /var/lib/olivesmart/keys && chown -R app:app /app /var/lib/olivesmart
WORKDIR /app
COPY --from=build /build/target/auth-service-0.1.0-SNAPSHOT.jar app.jar
COPY --from=build /build/healthcheck /opt/healthcheck
USER app
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
