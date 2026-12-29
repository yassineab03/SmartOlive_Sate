def javaChecks(String module) {
    withEnv(["OLIVESMART_MODULE=${module}"]) {
        sh 'sh infra/jenkins/with-ci-slot.sh sh infra/jenkins/check-java.sh "$OLIVESMART_MODULE"'
    }
}

def sonarChecks(String module) {
    withEnv(["OLIVESMART_MODULE=${module}"]) {
        withCredentials([string(credentialsId: "olivesmart-sonar-${module}", variable: 'SONAR_TOKEN')]) {
            sh 'sh infra/jenkins/with-ci-slot.sh sh infra/sonar/scan.sh "$OLIVESMART_MODULE"'
        }
    }
}

pipeline {
    // The existing Windows agent belongs to another project.
    agent { label 'built-in' }
    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        disableRestartFromStage()
        skipStagesAfterUnstable()
        parallelsAlwaysFailFast()
        timestamps()
        timeout(time: 120, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '15', artifactNumToKeepStr: '5'))
    }
    parameters {
        booleanParam(name: 'DEPLOY_TO_DEV', defaultValue: false,
                     description: 'After all tests and Quality Gates pass, build the images and update only the local OliveSmart deployment.')
    }
    environment {
        OLIVESMART_DOCKER_CLI = '/var/jenkins_home/tools/tp30-27.5.1/bin/docker'
        OLIVESMART_MAVEN = '/var/jenkins_home/tools/hudson.tasks.Maven_MavenInstallation/maven/bin/mvn'
        SONAR_HOST_URL = 'http://host.docker.internal:9999'
        OLIVESMART_COMPOSE_PROJECT = 'olivesmart'
        OLIVESMART_IMAGE_PREFIX = 'olivesmart'
        OLIVESMART_CI_CPUS = '2'
        OLIVESMART_CI_MEMORY = '2g'
    }
    stages {
        stage('Checkout dev') {
            steps {
                script {
                    if (!isUnix()) { error('OliveSmart requires the existing Linux Jenkins node.') }
                    if (env.CHANGE_ID || (env.BRANCH_NAME && env.BRANCH_NAME != 'dev')) {
                        error('This trusted pipeline accepts dev only; no PR or other branch.')
                    }
                    def revision = checkout scm
                    if (!(revision.GIT_BRANCH in ['origin/dev', 'dev'])) {
                        error('Configure this job SCM to build only origin/dev.')
                    }
                    env.OLIVESMART_IMAGE_TAG = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                }
            }
        }
        stage('Verify tools') {
            steps { sh 'sh infra/jenkins/preflight.sh' }
        }
        stage('Prepare OliveSmart Buildx') {
            when { expression { params.DEPLOY_TO_DEV } }
            steps { sh 'sh infra/jenkins/prepare-buildx.sh' }
        }
        stage('Build, tests and SonarQube by component') {
            parallel {
                stage('Frontend — Next.js') {
                    stages {
                        stage('Build and test Frontend') {
                            steps { sh 'sh infra/jenkins/with-ci-slot.sh sh infra/jenkins/check-frontend.sh' }
                        }
                        stage('SonarQube Frontend') { steps { sonarChecks('frontend') } }
                    }
                }
                stage('inference-service — FastAPI') {
                    stages {
                        stage('Inference tests and coverage') {
                            steps { sh 'sh infra/jenkins/with-ci-slot.sh sh infra/jenkins/check-inference.sh' }
                        }
                        stage('SonarQube Inference') { steps { sonarChecks('inference-service') } }
                    }
                }
                stage('api-gateway') {
                    stages {
                        stage('Build and test Gateway') { steps { javaChecks('api-gateway') } }
                        stage('SonarQube Gateway') { steps { sonarChecks('api-gateway') } }
                    }
                }
                stage('auth-service') {
                    stages {
                        stage('Build and test Auth') { steps { javaChecks('auth-service') } }
                        stage('SonarQube Auth') { steps { sonarChecks('auth-service') } }
                    }
                }
                stage('orchard-service') {
                    stages {
                        stage('Build and test Orchard') { steps { javaChecks('orchard-service') } }
                        stage('SonarQube Orchard') { steps { sonarChecks('orchard-service') } }
                    }
                }
                stage('analysis-service') {
                    stages {
                        stage('Build and test Analysis') { steps { javaChecks('analysis-service') } }
                        stage('SonarQube Analysis') { steps { sonarChecks('analysis-service') } }
                    }
                }
            }
        }
        stage('Verify all six Quality Gates for this commit') {
            steps {
                script {
                    if (currentBuild.currentResult != 'SUCCESS') { error('Tests or analyses did not succeed.') }
                }
                sh 'sh deploy/assert-gates.sh'
            }
        }
        stage('Prepare OliveSmart monitoring') {
            when { expression { params.DEPLOY_TO_DEV } }
            steps {
                sh 'sh deploy/assert-gates.sh'
                withCredentials([file(credentialsId: 'olivesmart-monitoring-env', variable: 'MONITORING_ENV_FILE')]) {
                    sh 'sh deploy/monitoring/prepare.sh'
                }
            }
        }
        stage('Build all six validated images') {
            when { expression { params.DEPLOY_TO_DEV } }
            steps { sh 'sh infra/jenkins/build-images.sh' }
        }
        stage('Deploy OliveSmart dev') {
            when { expression { params.DEPLOY_TO_DEV } }
            steps {
                script {
                    if (currentBuild.currentResult != 'SUCCESS') { error('Deployment blocked: build is not successful.') }
                }
                withCredentials([file(credentialsId: 'olivesmart-env', variable: 'ENV_FILE'),
                                 file(credentialsId: 'olivesmart-monitoring-env', variable: 'MONITORING_ENV_FILE')]) {
                    sh 'sh deploy/up.sh'
                }
            }
        }
        stage('Deploy and verify Prometheus and Grafana') {
            when { expression { params.DEPLOY_TO_DEV } }
            steps {
                withCredentials([file(credentialsId: 'olivesmart-monitoring-env', variable: 'MONITORING_ENV_FILE')]) {
                    sh 'sh deploy/monitoring/up.sh'
                }
            }
        }
    }
    post {
        always {
            junit testResults: 'reports/*-tests.xml,backend/*/target/surefire-reports/TEST-*.xml',
                  allowEmptyResults: true
            archiveArtifacts artifacts: 'reports/*-coverage.xml,reports/quality-gates/*.ok,backend/*/target/site/jacoco/jacoco.xml',
                             allowEmptyArchive: true, onlyIfSuccessful: false
        }
        success {
            script {
                echo params.DEPLOY_TO_DEV ? 'OliveSmart dev deployed after all checks.' :
                    'Tests and six Quality Gates passed. Deployment was not requested.'
            }
        }
        failure { echo 'Pipeline failed: downstream deployment is blocked; no volume cleanup is performed.' }
    }
}
