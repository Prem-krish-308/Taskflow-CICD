pipeline {
  agent { label 'taskflow-linux' }
  options { disableConcurrentBuilds(); timestamps(); skipDefaultCheckout(true) }
  parameters {
    string(name: 'VERSION', defaultValue: '', description: 'Release version x.y.z')
    string(name: 'REVISION', defaultValue: '', description: 'Validated Dev GitOps full SHA')
  }
  environment { RELEASE_APPROVERS = 'REPLACE_APPROVER_IDS' }
  stages {
    stage('Checkout and validate') {
      steps {
        deleteDir()
        checkout scm
        withCredentials([gitUsernamePassword(credentialsId: 'source-reader', gitToolName: 'Default')]) {
        sh '''#!/usr/bin/env bash
          set -euo pipefail
          [[ "$VERSION" =~ ^[0-9]+\\.[0-9]+\\.[0-9]+$ ]]
          git fetch origin '+refs/heads/*:refs/remotes/origin/*'
          test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
          test "$RELEASE_APPROVERS" != REPLACE_APPROVER_IDS
        '''
        }
      }
    }
    stage('Release approval and execution') {
      steps {
        lock(resource: 'taskflow-release-management') {
          timeout(time: 60, unit: 'MINUTES') {
            input message: "Approve preparation of validated Dev release ${params.VERSION}?", submitter: env.RELEASE_APPROVERS
          }
          withCredentials([usernamePassword(credentialsId: 'gitops-writer', usernameVariable: 'GIT_USER', passwordVariable: 'GIT_TOKEN')]) {
            sh '''#!/usr/bin/env bash
          set -euo pipefail
          set +x
          export GIT_TERMINAL_PROMPT=0
          export GIT_ASKPASS=$(mktemp)
          trap 'rm -f "$GIT_ASKPASS"' EXIT
          printf '%s\\n' '#!/bin/sh' 'case "$1" in *Username*) printf "%s" "$GIT_USER";; *) printf "%s" "$GIT_TOKEN";; esac' > "$GIT_ASKPASS"
          chmod 700 "$GIT_ASKPASS"
          git clone --branch main https://github.com/Prem-krish-308/Taskflow-GitOps.git gitops
          git -C gitops config user.name taskflow-jenkins
          git -C gitops config user.email taskflow-jenkins@example.invalid
          python3 -m venv .release-venv
          .release-venv/bin/pip install -r scripts/requirements.txt
          SOURCE_SHA=$(git rev-parse --verify "refs/remotes/origin/release/$VERSION^{commit}")
          .release-venv/bin/python scripts/gitops.py prepare --version "$VERSION" --revision "$REVISION" --source-sha "$SOURCE_SHA"
            '''
          }
        }
      }
    }
  }
  post { always { deleteDir() } }
}
