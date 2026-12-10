pipeline {
  agent { label 'taskflow-linux' }
  options { disableConcurrentBuilds(); timestamps(); skipDefaultCheckout(true) }
  environment {
    SERVICE = 'analytics-service'
    AWS_REGION = 'ap-southeast-2'
    REGISTRY = '739854784190.dkr.ecr.ap-southeast-2.amazonaws.com'
    IMAGE = "${REGISTRY}/taskflow-${SERVICE}"
  }
  stages {
    stage('Checkout') {
      steps {
        checkout scm
        script {
          env.IMAGE_TAG = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
        }
      }
    }
    stage('Tests') { steps { dir("src/${SERVICE}") { sh 'python3 -m venv .venv && .venv/bin/pip install -r requirements-test.txt coverage==7.6.12 && .venv/bin/coverage run -m pytest && .venv/bin/coverage xml' } } }
    stage('SonarQube') { 
      when {
        branch 'develop'
      }
      steps { dir("src/${SERVICE}") { withSonarQubeEnv('TaskFlow-SonarQube') { sh 'sonar-scanner' } } } }
    stage('Quality gate') { 
      when {
        branch 'develop'
      }
      steps { timeout(time: 10, unit: 'MINUTES') { waitForQualityGate abortPipeline: true } } }
    stage('Build and scan') {
      when { anyOf { branch 'develop'; branch 'release/*'; branch 'hotfix/*' } }
      steps {
        sh 'docker build --pull --no-cache -t "$IMAGE:$IMAGE_TAG" "src/$SERVICE"'
        // Authenticate and reuse the actual immutable image on a rerun, if present.
        sh '''#!/usr/bin/env bash
          set -euo pipefail
          set +x
          export DOCKER_CONFIG=$(mktemp -d)
          trap 'rm -rf "$DOCKER_CONFIG"' EXIT
          aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$REGISTRY"
          if aws ecr describe-images --repository-name "taskflow-$SERVICE" --image-ids imageTag="$IMAGE_TAG" --region "$AWS_REGION" > /dev/null 2> ecr-error.txt; then
            docker pull "$IMAGE:$IMAGE_TAG"
            docker image inspect "$IMAGE:$IMAGE_TAG" --format '{{range .RepoDigests}}{{println .}}{{end}}' | grep -F "$IMAGE@sha256:" | cut -d@ -f2 > existing-digest.txt
            test -s existing-digest.txt
          elif ! grep -q ImageNotFoundException ecr-error.txt; then
            cat ecr-error.txt >&2
            exit 1
          fi
        '''
        sh '''
          trivy image --cache-dir /var/lib/jenkins/.cache/trivy --timeout 15m --scanners vuln --exit-code 0 --format json --output trivy-report.json "$IMAGE:$IMAGE_TAG"
        '''
        archiveArtifacts artifacts: 'trivy-report.json', fingerprint: true
        sh '''
          trivy image --cache-dir /var/lib/jenkins/.cache/trivy --timeout 15m --scanners vuln --exit-code 1 --severity CRITICAL "$IMAGE:$IMAGE_TAG"
        '''
        sh '''
          trivy image --cache-dir /var/lib/jenkins/.cache/trivy --timeout 15m --scanners vuln --exit-code 1 --severity HIGH --ignore-unfixed "$IMAGE:$IMAGE_TAG"
        '''
      }
    }
    stage('Publish') {
      when { anyOf { branch 'develop'; branch 'release/*'; branch 'hotfix/*' } }
      steps {
        sh '''#!/usr/bin/env bash
          set -euo pipefail
          set +x
          export DOCKER_CONFIG=$(mktemp -d)
          trap 'rm -rf "$DOCKER_CONFIG"' EXIT
          aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$REGISTRY"
          if [ ! -s existing-digest.txt ]; then
            docker push "$IMAGE:$IMAGE_TAG"
          fi
          aws ecr describe-images --repository-name "taskflow-$SERVICE" --image-ids imageTag="$IMAGE_TAG" --region "$AWS_REGION" --query 'imageDetails[0].imageDigest' --output text > image-digest.txt
          grep -Eq '^sha256:[a-f0-9]{64}$' image-digest.txt
          if [ -s existing-digest.txt ]; then
            grep -Fxq "$(cat image-digest.txt)" existing-digest.txt
          fi
        '''
        archiveArtifacts artifacts: 'image-digest.txt', fingerprint: true
      }
    }
    stage('Update Dev GitOps') { 
      when {
        branch 'develop'
      }
      steps {
      withCredentials([usernamePassword(credentialsId: 'gitops-writer', usernameVariable: 'GIT_USER', passwordVariable: 'GIT_TOKEN')]) {
        sh '''#!/usr/bin/env bash
          set -euo pipefail
          set +x
          export GIT_TERMINAL_PROMPT=0
          export GIT_ASKPASS=$(mktemp)
          trap 'rm -f "$GIT_ASKPASS"' EXIT
          printf '%s\\n' '#!/bin/sh' 'case "$1" in *Username*) printf "%s" "$GIT_USER";; *) printf "%s" "$GIT_TOKEN";; esac' > "$GIT_ASKPASS"
          chmod 700 "$GIT_ASKPASS"
          rm -rf gitops
          git clone https://github.com/Prem-krish-308/Taskflow-GitOps.git gitops
          git -C gitops config user.name taskflow-jenkins
          git -C gitops config user.email taskflow-jenkins@example.invalid
          python3 -m venv .gitops-venv
          .gitops-venv/bin/pip install -r scripts/requirements.txt
          .gitops-venv/bin/python scripts/gitops.py update --service "$SERVICE" --image "$IMAGE" --tag "$IMAGE_TAG" --digest "$(cat image-digest.txt)"
        '''
      }
    } }
  }
  post { always { deleteDir() } }
}
