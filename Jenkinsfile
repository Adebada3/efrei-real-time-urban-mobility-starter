pipeline {

    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        skipDefaultCheckout(true)
        buildDiscarder(logRotator(numToKeepStr: '5'))
        timeout(time: 45, unit: 'MINUTES')
    }

    environment {
        SONAR_HOST_URL = 'http://sonarqube:9000'
        SONAR_NETWORK = 'mobility-sonarqube_sonar-network'
        PYTHON_IMAGE = 'python:3.13-slim-bookworm'
        SCANNER_IMAGE = 'sonarsource/sonar-scanner-cli:latest'
        DEPLOY_DIR = '/Users/cherylecheryle/Documents/projet_CICD/urban-mobility-deploy'
    }

    stages {

        stage('Checkout') {
            steps {
                deleteDir()
                checkout scm

                script {
                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse --short HEAD',
                        returnStdout: true
                    ).trim()
                }

                sh 'git log -1 --oneline'

                echo "Build version: ${env.IMAGE_TAG}"
            }
        }

        stage('Prepare Environment') {
            steps {
                sh '''
                    set -e

                    docker version
                    docker compose version
                    docker pull "$PYTHON_IMAGE"

                    test -d "$DEPLOY_DIR"
                    test -f "$DEPLOY_DIR/.env"
                    test -f "$DEPLOY_DIR/current-version"
                    test -f "$DEPLOY_DIR/docker-compose.yml"
                    test -f "$DEPLOY_DIR/docker-compose.app.yml"
                    test -f "$DEPLOY_DIR/docker-compose.prod.yml"

                    bash -n cicd/scripts/deploy.sh
                    bash -n cicd/scripts/verify.sh

                    echo "Deployment environment ready."
                '''
            }
        }

        stage('Run Tests') {
            steps {
                sh '''
                    docker run --rm \
                      --volumes-from mobility-jenkins \
                      -w "$WORKSPACE" \
                      "$PYTHON_IMAGE" \
                      sh -c '
                        pip install --no-cache-dir -r requirements.txt &&
                        python -m pytest --cov \
                          --cov-report=term-missing \
                          --cov-report=xml \
                          --junitxml=test-results.xml \
                          --cov-fail-under=80
                      '
                '''
            }

            post {
                always {
                    junit testResults: 'test-results.xml',
                          allowEmptyResults: true

                    archiveArtifacts artifacts: 'coverage.xml',
                                     allowEmptyArchive: true
                }
            }
        }

        stage('SonarQube and Quality Gate') {
            steps {
                withCredentials([
                    string(
                        credentialsId: 'sonarqube-token',
                        variable: 'SONAR_TOKEN'
                    )
                ]) {
                    sh '''
                        docker run --rm \
                          --platform linux/amd64 \
                          --network "$SONAR_NETWORK" \
                          --volumes-from mobility-jenkins \
                          -w "$WORKSPACE" \
                          -e SONAR_HOST_URL \
                          -e SONAR_TOKEN \
                          "$SCANNER_IMAGE" \
                          -Dsonar.qualitygate.wait=true \
                          -Dsonar.qualitygate.timeout=300
                    '''
                }
            }
        }

        stage('Build Docker Images') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'DOCKERHUB_USER',
                        passwordVariable: 'DOCKERHUB_TOKEN'
                    )
                ]) {
                    sh '''
                        set -e

                        for service in backend frontend pipeline
                        do
                          docker build \
                            --platform linux/arm64 \
                            -f "docker/Dockerfile.$service" \
                            -t "$DOCKERHUB_USER/mobility-$service:$IMAGE_TAG" \
                            -t "$DOCKERHUB_USER/mobility-$service:latest" \
                            .
                        done
                    '''
                }
            }
        }

        stage('Publish Docker Hub') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'DOCKERHUB_USER',
                        passwordVariable: 'DOCKERHUB_TOKEN'
                    )
                ]) {
                    sh '''
                        set -e
                        set +x

                        export DOCKER_CONFIG="$(mktemp -d)"
                        trap 'rm -rf "$DOCKER_CONFIG"' EXIT

                        printf '%s' "$DOCKERHUB_TOKEN" | \
                          docker login \
                            --username "$DOCKERHUB_USER" \
                            --password-stdin

                        for service in backend frontend pipeline
                        do
                          docker push \
                            "$DOCKERHUB_USER/mobility-$service:$IMAGE_TAG"

                          docker push \
                            "$DOCKERHUB_USER/mobility-$service:latest"
                        done

                        docker logout
                    '''
                }
            }
        }

        stage('Deploy') {
            steps {
                echo "Deploying version: ${env.IMAGE_TAG}"

                sh '''
                    bash cicd/scripts/deploy.sh
                '''
            }
        }

        stage('Verify Deployment') {
            steps {
                sh '''
                    bash cicd/scripts/verify.sh
                '''

                echo "Deployment verified: ${env.IMAGE_TAG}"
            }
        }
    }

    post {

        success {
            echo 'CI/CD completed successfully.'
            echo "Deployed version: ${env.IMAGE_TAG}"
        }

        failure {
            echo 'CI/CD pipeline failed.'
            echo 'Check deployment and rollback logs.'
        }

        always {
            echo 'Pipeline execution completed.'
        }
    }
}