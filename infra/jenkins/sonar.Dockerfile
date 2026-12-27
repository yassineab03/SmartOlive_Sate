FROM sonarsource/sonar-scanner-cli:12.2@sha256:a3f4215076706c95a17a68c19322ee916e40a3acd081a8c1a1e839e0194afa57

WORKDIR /workspace
# Docker Pipeline and the shared runner must be able to execute arbitrary commands.
ENTRYPOINT []
CMD ["sonar-scanner", "--version"]
