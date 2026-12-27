def javaChecks(String module) {
    withEnv(["OLIVESMART_MODULE=${module}"]) {
        sh 'sh infra/jenkins/check-java.sh "$OLIVESMART_MODULE"'
    }
}

def sonarChecks(String module) {
    withEnv(["OLIVESMART_MODULE=${module}"]) {
        withCredentials([string(credentialsId: "olivesmart-sonar-${module}", variable: 'SONAR_TOKEN')]) {
            sh 'sh infra/sonar/scan.sh "$OLIVESMART_MODULE"'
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
                     description: 'Après tous les tests et Quality Gates, construire les images et mettre à jour uniquement OliveSmart local.')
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
        stage('Checkout dev et prérequis') {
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
                sh 'sh infra/jenkins/preflight.sh'
            }
        }
        stage('Tests parallèles — Web et IA') {
            parallel {
                stage('Next.js — lint, build et Playwright') {
                    steps { sh 'sh infra/jenkins/check-frontend.sh' }
                }
                stage('FastAPI — tests et couverture') {
                    steps {
                        sh '''
                            sh infra/jenkins/run-tool.sh python python scripts/check_structure.py
                            sh infra/jenkins/run-tool.sh python python scripts/test_pipeline_guards.py
                            sh infra/jenkins/run-tool.sh python python -m pytest ai/inference-service/tests \
                              -q -p no:cacheprovider --junitxml=reports/inference-tests.xml \
                              --cov=ai/inference-service/app --cov-report=xml:reports/inference-coverage.xml
                        '''
                    }
                }
            }
        }
        stage('Tests parallèles — Gateway et Auth') {
            parallel {
                stage('Tests Gateway') { steps { javaChecks('api-gateway') } }
                stage('Tests Auth') { steps { javaChecks('auth-service') } }
            }
        }
        stage('Tests parallèles — Parcelles et Analyses') {
            parallel {
                stage('Tests Parcelles') { steps { javaChecks('orchard-service') } }
                stage('Tests Analyses') { steps { javaChecks('analysis-service') } }
            }
        }
        stage('SonarQube parallèle — Web et IA') {
            parallel {
                stage('Quality Gate Web') { steps { sonarChecks('frontend') } }
                stage('Quality Gate IA') { steps { sonarChecks('inference-service') } }
            }
        }
        stage('SonarQube parallèle — Gateway et Auth') {
            parallel {
                stage('Quality Gate Gateway') { steps { sonarChecks('api-gateway') } }
                stage('Quality Gate Auth') { steps { sonarChecks('auth-service') } }
            }
        }
        stage('SonarQube parallèle — Parcelles et Analyses') {
            parallel {
                stage('Quality Gate Parcelles') { steps { sonarChecks('orchard-service') } }
                stage('Quality Gate Analyses') { steps { sonarChecks('analysis-service') } }
            }
        }
        stage('Vérifier les six Quality Gates du commit') {
            steps {
                script {
                    if (currentBuild.currentResult != 'SUCCESS') { error('Tests or analyses did not succeed.') }
                }
                sh 'sh deploy/assert-gates.sh'
            }
        }
        stage('Construire les six images validées') {
            when { expression { params.DEPLOY_TO_DEV } }
            steps { sh 'sh infra/jenkins/build-images.sh' }
        }
        stage('Déployer OliveSmart dev') {
            when { expression { params.DEPLOY_TO_DEV } }
            steps {
                script {
                    if (currentBuild.currentResult != 'SUCCESS') { error('Deployment blocked: build is not successful.') }
                }
                withCredentials([file(credentialsId: 'olivesmart-env', variable: 'ENV_FILE')]) {
                    sh 'sh deploy/up.sh'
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
