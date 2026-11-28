# 사용자 볼트 등록부

초기에는 등록된 볼트가 없습니다. 중앙과 LAB은 이 표에 넣지 않습니다. 사용자가 요청한 프로젝트·보관함만 확인 후 등록합니다. 경로는 이 파일이 있는 central-vault/ 기준입니다.

| ID | 유형 | 볼트 경로 | 상태 | 설명 |
| --- | --- | --- | --- | --- |

유형은 project 또는 archive, 상태는 candidate(등록 대기)·active(사용 중)·archived(종료 보존)입니다. ID는 고유한 영문 소문자·숫자·하이픈입니다. project는 ../projects/<이름>, archive는 ../archives/<이름> 직접 하위에 둡니다. 등록부와 PROJECT.md 또는 VAULT.md의 ID·상태를 함께 바꿉니다. archived project는 유형을 유지하며 자동 일기·로그 대상에서 제외합니다.
