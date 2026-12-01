---
name: lint
description: lint AI 보조 절차
---
# lint

사용자 요청 때 [LAB 기준](../../../FRAMEWORK.md)과 [중앙 /lint 절차](../../../../central-vault/VAULT_WORKFLOW.md#ingest--query--lint)를 읽습니다. 대상 볼트의 유형, 등록 상태, 실제 경로를 확인합니다.

볼트 구조를 점검하거나 재정렬할 때는 [구조 설계와 재정렬](../../../../central-vault/VAULT_WORKFLOW.md#구조-설계와-재정렬)에 따라 읽기 전용으로 진단하고, 수정안을 보여 준 뒤 사용자가 승인한 항목만 적용합니다. 볼트 간 전달도 초안 승인 뒤 수행합니다. 이 절차는 사용자 요청 때 수행하며, 확인 결과와 남은 문제를 보고합니다.
