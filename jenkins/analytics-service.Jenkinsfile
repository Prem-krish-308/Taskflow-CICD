pipeline {
  agent { label 'taskflow-linux' }
  options { disableConcurrentBuilds(); timestamps(); skipDefaultCheckout(true) }
  environment {
    SERVICE = 'analytics-service'
    REGISTRY = 'REPLACE_REGISTRY'
    IMAGE = "${REGISTRY}/docker-local/taskflow-${SERVICE}"
  }
  stages {
    stage('Checkout') { steps { checkout scm } }
    stage('Tests') { steps { dir("src/${SERVICE}") { sh 'python3 -m venv .venv && .venv/bin/pip install -r requirements-test.txt coverage==7.6.12 && .venv/bin/coverage run -m pytest && .venv/bin/coverage xml' } } }
    stage('SonarQube') { steps { dir("src/${SERVICE}") { withSonarQubeEnv('TaskFlow-SonarQube') { sh 'sonar-scanner' } } } }
    stage('Quality gate') { when { branch 'develop' } steps { timeout(time: 10, unit: 'MINUTES') { waitForQualityGate abortPipeline: true } } }
    stage('Build and scan') { when { anyOf { branch 'develop'; branch 'release/*'; branch 'hotfix/*' } } steps {
      sh 'docker build -t "$IMAGE:$GIT_COMMIT" src/$SERVICE'
      sh 'trivy image --exit-code 1 --severity HIGH,CRITICAL "$IMAGE:$GIT_COMMIT"'
    } }
    stage('Publish') { when { anyOf { branch 'develop'; branch 'release/*'; branch 'hotfix/*' } } steps {
      withCredentials([usernamePassword(credentialsId: 'jfrog-docker', usernameVariable: 'REG_USER', passwordVariable: 'REG_TOKEN')]) {
        sh '''#!/usr/bin/env bash
          set -euo pipefail
          set +x
          export DOCKER_CONFIG=$(mktemp -d)
          trap 'rm -rf "$DOCKER_CONFIG"' EXIT
          printf '%s' "$REG_TOKEN" | docker login "$REGISTRY" -u "$REG_USER" --password-stdin
          docker push "$IMAGE:$GIT_COMMIT"
          docker image inspect "$IMAGE:$GIT_COMMIT" --format '{{range .RepoDigests}}{{println .}}{{end}}' | grep -F "$IMAGE@sha256:" | head -1 | cut -d@ -f2 > image-digest.txt
          test -s image-digest.txt
        '''
      }
      archiveArtifacts artifacts: 'image-digest.txt', fingerprint: true
    } }
    stage('Update Dev GitOps') { when { branch 'develop' } steps {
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
          .gitops-venv/bin/python scripts/gitops.py update --service "$SERVICE" --image "$IMAGE" --tag "$GIT_COMMIT" --digest "$(cat image-digest.txt)"
        '''
      }
    } }
  }
  post { always { deleteDir() } }
}
