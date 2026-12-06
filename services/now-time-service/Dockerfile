# Build stage: full JDK + Gradle, produces the executable jar.
FROM gradle:8.14-jdk21 AS build
WORKDIR /app
COPY settings.gradle build.gradle ./
COPY src ./src
RUN gradle --no-daemon bootJar

# Runtime stage: Java runtime only, no build tools.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /app/build/libs/now-time-service-*.jar app.jar
USER nobody
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
