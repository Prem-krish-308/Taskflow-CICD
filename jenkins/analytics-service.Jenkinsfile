pipeline {
  agent { label 'taskflow-linux' }
  options { disableConcurrentBuilds(); timestamps(); skipDefaultCheckout(true) }
  environment {
    SERVICE = 'analytics-service'
    AWS_REGION = 'ap-southeast-2'

    AWS_ACCOUNT_ID = "${sh(script: 'aws sts get-caller-identity --query Account --output text', returnStdout: true).trim()}"

    REGISTRY = "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
    IMAGE = "${REGISTRY}/taskflow-${SERVICE}"
 }
  stages {
    stage('Checkout') {
      steps {
        checkout scm
        script {
          env.IMAGE_TAG = sh(script: 'git rev-parse --verify HEAD', returnStdout: true).trim()
        }
        echo "Image tag: ${env.IMAGE_TAG}"
      }
    }
    stage('Tests') { steps { dir("src/${SERVICE}") { sh 'python3 -m venv .venv && .venv/bin/pip install -r requirements-test.txt coverage==7.6.12 && .venv/bin/coverage run -m pytest && .venv/bin/coverage xml' } } }
    stage('SonarQube') { steps { dir("src/${SERVICE}") { withSonarQubeEnv('TaskFlow-SonarQube') { sh 'sonar-scanner' } } } }
    stage('Quality gate') {
      when {
        branch 'develop'
      }
      steps {
        timeout(time: 10, unit: 'MINUTES') {
          waitForQualityGate abortPipeline: true
        }
      }
    }
    stage('Build and scan') {
      when {
        anyOf {
          branch 'develop'
          branch 'release/*'
          branch 'hotfix/*'
        }
      }
      steps {
      sh 'docker build --pull -t "$IMAGE:$IMAGE_TAG" src/$SERVICE'
      sh 'trivy image --cache-dir /var/lib/jenkins/.cache/trivy --timeout 15m --exit-code 1 --severity HIGH,CRITICAL "$IMAGE:$IMAGE_TAG"'
      }
    }
    stage('Publish') {
    when {
        anyOf {
            branch 'develop'
            branch 'release/*'
            branch 'hotfix/*'
        }
    }
    steps {
        sh '''#!/usr/bin/env bash
            set -euo pipefail
            set +x

            export DOCKER_CONFIG=$(mktemp -d)
            trap 'rm -rf "$DOCKER_CONFIG"' EXIT

            aws ecr get-login-password \
                --region "$AWS_REGION" | \
                docker login \
                --username AWS \
                --password-stdin "$REGISTRY"

            if DIGEST=$(aws ecr describe-images \
                --repository-name "taskflow-$SERVICE" \
                --image-ids imageTag="$IMAGE_TAG" \
                --region "$AWS_REGION" \
                --query 'imageDetails[0].imageDigest' \
                --output text 2>/dev/null); then

                printf '%s\\n' "$DIGEST" > image-digest.txt

            else

                docker push "$IMAGE:$IMAGE_TAG"

                aws ecr describe-images \
                    --repository-name "taskflow-$SERVICE" \
                    --image-ids imageTag="$IMAGE_TAG" \
                    --region "$AWS_REGION" \
                    --query 'imageDetails[0].imageDigest' \
                    --output text > image-digest.txt
            fi

            grep -Eq '^sha256:[a-f0-9]{64}$' image-digest.txt
        '''

        archiveArtifacts artifacts: 'image-digest.txt',
                         fingerprint: true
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
      }
    }
  }
  post { always { deleteDir() } }
}
