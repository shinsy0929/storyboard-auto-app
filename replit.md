# 이러닝 스토리보드 자동 생성 시스템

## Overview
AI 기반 이러닝 영상 콘텐츠 제작을 위한 스토리보드 자동 생성 시스템입니다. 스크립트 정제, 장면 분리, 템플릿 기반 PPT 생성을 자동화합니다.

## Project Architecture

### 기술 스택
- **프레임워크**: Streamlit (Python)
- **AI**: OpenAI GPT-5 (장면 분리용), 로컬 규칙 기반 정제
- **문서 처리**: python-pptx, python-docx, PyPDF2

### 디렉토리 구조
```
├── app.py                 # 메인 Streamlit 앱 (5단계 워크플로우)
├── utils/
│   ├── file_processor.py  # 파일 텍스트 추출 (txt, docx, pptx, pdf)
│   ├── ai_service.py      # AI 장면 분리 (주제 기반, 샘플 학습)
│   ├── local_refiner.py   # 로컬 텍스트 정제 (맞춤법, 불용어)
│   └── ppt_generator.py   # PPT/DOCX 생성
├── templates/             # 사용자 템플릿 저장
└── attached_assets/       # 기본 템플릿 파일
```

## 5-Step Workflow

1. **STEP 1 - 파일 업로드**: 차시 번호 입력, 스크립트 파일 업로드 (txt/docx/pptx/pdf)
2. **STEP 2 - 텍스트 정제**: 로컬 규칙 기반 맞춤법 교정, Diff View로 변경 확인, 편집 가능
3. **STEP 3 - 장면 분리**: 3가지 옵션 (AI 주제 기반, 샘플 학습, 규칙 기반)
4. **STEP 4 - 검수/수정**: 장면 추가/삭제/순서변경, 실시간 자동 넘버링
5. **STEP 5 - 다운로드**: 스토리보드(pptx), 스크립트(docx/txt), 촬영 스크립트(pptx)

## Key Features
- 로컬 규칙 기반 텍스트 정제 (맞춤법, 불용어 제거) - API 호출 없음
- final_text를 단일 소스로 사용 (STEP 2 → STEP 5까지 일관성 유지)
- 3가지 장면 분리 방식 지원
- 템플릿 기반 PPT 자동 생성 (템플릿 슬라이드 미수정, 복사 후 텍스트 삽입)
- 실시간 페이지 넘버링 (차시_페이지번호 형식)
- Diff View로 원본/최종 텍스트 비교

## Recent Changes
- 2025-12-12: STEP 2 로컬 정제로 전환 (OpenAI API 미사용)
- 2025-12-12: final_text를 단일 소스로 설정 (STEP 3, 4, 5 연동)
- 2025-12-12: PPT 생성 로직 수정 (템플릿 복사 → 텍스트 삽입 순서)
- 2025-12-12: 초기 MVP 구현 완료
