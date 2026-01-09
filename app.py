import streamlit as st
import os
import io
import uuid
from pathlib import Path

from utils.file_processor import extract_text, get_supported_extensions
from utils.ai_service import split_scenes_by_topic, split_scenes_by_sample, split_scenes_by_rule
from utils.local_refiner import refine_text_local, generate_diff_html, generate_highlighted_text
from utils.ppt_generator import (
    generate_storyboard_pptx,
    generate_script_pptx,
    generate_script_docx,
    generate_script_txt,
    update_page_numbers
)

st.set_page_config(
    page_title="이러닝 스토리보드 자동 생성",
    page_icon="📚",
    layout="wide"
)

TEMPLATE_DIR = Path("templates")
TEMPLATE_DIR.mkdir(exist_ok=True)

SB_TEMPLATE_PATH = TEMPLATE_DIR / "sb_template.pptx"
SCRIPT_TEMPLATE_PATH = TEMPLATE_DIR / "script_template.pptx"

ATTACHED_SB_TEMPLATE = Path("attached_assets/sb_template_1765509334198.pptx")
ATTACHED_SCRIPT_TEMPLATE = Path("attached_assets/script_template_1765509334198.pptx")


def create_scene(text: str) -> dict:
    """Create a scene object with unique ID."""
    return {
        'id': str(uuid.uuid4()),
        'text': text
    }


def get_scene_texts(scenes: list) -> list:
    """Extract text list from scene objects for export."""
    return [s['text'] for s in scenes]


def init_session_state():
    """Initialize session state variables."""
    defaults = {
        'current_step': 1,
        'chapter_num': '',
        'original_text': '',
        'refined_text': '',
        'final_text': '',
        'sample_text': '',
        'scenes': [],
        'selected_scene_id': None,
        'split_option': 1,
        'sb_template_bytes': None,
        'script_template_bytes': None,
        'uploaded_script_file': None,
        'uploaded_sample_file': None,
        'refinement_done': False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    
    if st.session_state.sb_template_bytes is None and ATTACHED_SB_TEMPLATE.exists():
        with open(ATTACHED_SB_TEMPLATE, 'rb') as f:
            st.session_state.sb_template_bytes = f.read()
    
    if st.session_state.script_template_bytes is None and ATTACHED_SCRIPT_TEMPLATE.exists():
        with open(ATTACHED_SCRIPT_TEMPLATE, 'rb') as f:
            st.session_state.script_template_bytes = f.read()


def render_step_indicator():
    """Render the 5-step progress indicator."""
    steps = [
        ("1", "파일 업로드"),
        ("2", "텍스트 정제"),
        ("3", "장면 분리"),
        ("4", "검수/수정"),
        ("5", "다운로드")
    ]
    
    cols = st.columns(5)
    for idx, (num, title) in enumerate(steps, 1):
        with cols[idx-1]:
            if idx < st.session_state.current_step:
                st.markdown(f"<div style='text-align:center; padding:10px; background-color:#4CAF50; color:white; border-radius:10px;'><b>✓ {title}</b></div>", unsafe_allow_html=True)
            elif idx == st.session_state.current_step:
                st.markdown(f"<div style='text-align:center; padding:10px; background-color:#2196F3; color:white; border-radius:10px;'><b>● {title}</b></div>", unsafe_allow_html=True)
            else:
                st.markdown(f"<div style='text-align:center; padding:10px; background-color:#e0e0e0; color:#666; border-radius:10px;'><b>○ {title}</b></div>", unsafe_allow_html=True)
    st.markdown("---")


def render_step1():
    """STEP 1: File Upload and Chapter Info."""
    st.header("📂 STEP 1: 파일 업로드 및 차시 정보 입력")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("차시 정보")
        chapter_num = st.text_input(
            "차시 번호 (필수)",
            value=st.session_state.chapter_num,
            placeholder="예: 01, 02, 1-1",
            help="스토리보드 페이지 번호에 사용됩니다 (예: 01_001, 01_002...)"
        )
        st.session_state.chapter_num = chapter_num
        
        st.subheader("스크립트 파일 업로드")
        script_file = st.file_uploader(
            "원고 파일을 업로드하세요 (TXT, DOCX, PPTX, PDF)",
            type=None,
            key="script_uploader",
            help="지원 형식: TXT, DOCX, PPTX, PDF. macOS Safari에서도 정상 작동합니다."
        )
        
        if script_file:
            st.session_state.uploaded_script_file = script_file
            try:
                text = extract_text(script_file.read(), script_file.name)
                st.session_state.original_text = text
                st.success(f"✓ '{script_file.name}' 파일이 업로드되었습니다.")
                with st.expander("업로드된 텍스트 미리보기", expanded=False):
                    st.text_area("원본 텍스트", text, height=200, disabled=True)
            except Exception as e:
                st.error(f"파일 처리 오류: {str(e)}")
    
    with col2:
        st.subheader("샘플 스토리보드 (선택)")
        sample_file = st.file_uploader(
            "샘플 SB 파일 (장면 분리 학습용, TXT/DOCX/PPTX/PDF)",
            type=None,
            key="sample_uploader",
            help="AI가 이 샘플의 패턴을 학습하여 장면을 분리합니다. macOS Safari 호환."
        )
        
        if sample_file:
            st.session_state.uploaded_sample_file = sample_file
            try:
                sample_text = extract_text(sample_file.read(), sample_file.name)
                st.session_state.sample_text = sample_text
                st.success(f"✓ 샘플 파일이 업로드되었습니다.")
            except Exception as e:
                st.error(f"샘플 파일 처리 오류: {str(e)}")
        
        st.subheader("템플릿 관리")
        
        sb_template = st.file_uploader(
            "스토리보드 템플릿 (sb_template.pptx)",
            type=['pptx'],
            key="sb_template_uploader"
        )
        if sb_template:
            st.session_state.sb_template_bytes = sb_template.read()
            st.success("✓ 스토리보드 템플릿 업로드 완료")
        elif st.session_state.sb_template_bytes:
            info_col, dl_col = st.columns([10, 1])
            with info_col:
                st.info("✓ 기본 스토리보드 템플릿 사용 중")
            with dl_col:
                st.download_button(
                    "⬇",
                    data=st.session_state.sb_template_bytes,
                    file_name="sb_template.pptx",
                    mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    key="download_sb_template",
                    help="기본 스토리보드 템플릿 다운로드"
                )
        
        script_template = st.file_uploader(
            "촬영 스크립트 템플릿 (script_template.pptx)",
            type=['pptx'],
            key="script_template_uploader"
        )
        if script_template:
            st.session_state.script_template_bytes = script_template.read()
            st.success("✓ 스크립트 템플릿 업로드 완료")
        elif st.session_state.script_template_bytes:
            st.info("✓ 기본 스크립트 템플릿 사용 중")
    
    st.markdown("---")
    col_prev, col_spacer, col_next = st.columns([1, 6, 1])
    with col_next:
        can_proceed = bool(st.session_state.chapter_num and st.session_state.original_text)
        if st.button("다음 단계 →", disabled=not can_proceed, use_container_width=True):
            st.session_state.current_step = 2
            st.rerun()
    
    if not can_proceed:
        st.warning("차시 번호와 스크립트 파일을 입력해주세요.")


def render_step2():
    """STEP 2: Text Refinement (Local algorithm, no API)."""
    import json
    import streamlit.components.v1 as components
    
    st.header("✍️ STEP 2: 원고 텍스트 정제 및 수정")
    
    original_text = st.session_state.original_text or ""
    
    title_col, copy_col = st.columns([8, 1])
    with title_col:
        st.subheader("원본 텍스트")
    with copy_col:
        copy_disabled = not original_text.strip()
        if st.button("📋", key="copy_original_btn", help="원본 텍스트 전체 복사", disabled=copy_disabled):
            st.session_state.copy_triggered = True
            st.session_state.text_to_copy = original_text
    
    if st.session_state.get('copy_triggered') and st.session_state.get('text_to_copy'):
        text_to_copy = st.session_state.text_to_copy
        json_text = json.dumps(text_to_copy)
        copy_js = f"""
        <div id="copy-container" style="position:fixed;left:-9999px;">
            <textarea id="copy-textarea">{text_to_copy.replace('<', '&lt;').replace('>', '&gt;')}</textarea>
        </div>
        <script>
        (function() {{
            const text = {json_text};
            const parentDoc = window.parent.document;
            
            function doCopy() {{
                if (navigator.clipboard && navigator.clipboard.writeText) {{
                    navigator.clipboard.writeText(text)
                        .then(() => console.log('Copy success via clipboard API'))
                        .catch(() => fallbackCopy());
                }} else {{
                    fallbackCopy();
                }}
            }}
            
            function fallbackCopy() {{
                const ta = parentDoc.createElement('textarea');
                ta.value = text;
                ta.style.cssText = 'position:fixed;left:-9999px;top:0;';
                parentDoc.body.appendChild(ta);
                ta.focus();
                ta.select();
                try {{
                    parentDoc.execCommand('copy');
                    console.log('Copy success via execCommand');
                }} catch(e) {{
                    console.error('Copy failed:', e);
                }}
                parentDoc.body.removeChild(ta);
            }}
            
            doCopy();
        }})();
        </script>
        """
        components.html(copy_js, height=0)
        st.success(f"✓ 원본 텍스트가 클립보드에 복사되었습니다! ({len(text_to_copy)}자)")
        st.session_state.copy_triggered = False
        st.session_state.text_to_copy = None
    
    st.text_area(
        "원본",
        value=original_text,
        height=400,
        key="original_display",
        disabled=True,
        label_visibility="collapsed"
    )
    
    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        st.link_button(
            "🔗 맞춤법 검사기 이동",
            url="https://nara-speller.co.kr/speller/",
            use_container_width=True
        )
    with btn_col2:
        inject_disabled = not original_text.strip()
        if st.button("✏️ 텍스트 직접 수정하기", use_container_width=True, type="primary", disabled=inject_disabled):
            st.session_state.manual_edit_value = original_text
            if 'manual_edit_key_counter' not in st.session_state:
                st.session_state.manual_edit_key_counter = 0
            st.session_state.manual_edit_key_counter += 1
            st.session_state.refinement_done = True
            st.rerun()
    
    st.markdown("---")
    st.subheader("텍스트 직접 수정")
    st.caption("원본 텍스트를 직접 수정할 수 있습니다. 수정 후 '텍스트 수정 완료' 버튼을 클릭하세요.")
    
    initial_value = st.session_state.get('manual_edit_value') or st.session_state.get('final_text') or ""
    
    edit_key_counter = st.session_state.get('manual_edit_key_counter', 0)
    manual_edit_text = st.text_area(
        "수동 수정 영역",
        value=initial_value,
        height=300,
        key=f"manual_edit_area_{edit_key_counter}",
        label_visibility="collapsed"
    )
    
    col_btn1, col_btn2, col_btn3 = st.columns([2, 1, 2])
    with col_btn2:
        if st.button("✅ 텍스트 수정 완료", use_container_width=True, type="primary"):
            st.session_state.final_text = manual_edit_text
            st.session_state.text_confirmed = True
            st.rerun()
    
    if st.session_state.get('text_confirmed'):
        st.success(f"✓ 텍스트가 최종 확정되었습니다! ({len(st.session_state.final_text)}자)")
    
    st.markdown("---")
    col_prev, col_spacer, col_next = st.columns([1, 6, 1])
    with col_prev:
        if st.button("← 이전", use_container_width=True):
            st.session_state.current_step = 1
            st.rerun()
    with col_next:
        can_proceed = st.session_state.get('text_confirmed', False) and bool(st.session_state.get('final_text'))
        if st.button("다음 단계 →", disabled=not can_proceed, use_container_width=True):
            st.session_state.current_step = 3
            st.rerun()
    
    if not can_proceed:
        st.warning("'텍스트 수정 완료' 버튼을 클릭하여 텍스트를 확정해주세요.")


def render_step3():
    """STEP 3: Scene Segmentation."""
    st.header("✂️ STEP 3: 장면 분리 규칙 설정 및 자동 생성")
    
    st.subheader("장면 분리 옵션 선택")
    
    split_option = st.radio(
        "장면 분리 방식을 선택하세요:",
        options=[1, 2, 3],
        format_func=lambda x: {
            1: "🧠 정보량/주제 기반 (AI 분석)",
            2: "📚 샘플 학습 기반 (AI 학습)" + (" ✓ 샘플 있음" if st.session_state.sample_text else " ⚠️ 샘플 필요"),
            3: "📏 규칙 기반(2~5문장 단위)"
        }[x],
        key="split_option_radio"
    )
    st.session_state.split_option = split_option
    
    if split_option == 3:
        sentences_per_scene = st.slider("장면당 문장 수", min_value=2, max_value=5, value=3)
    else:
        sentences_per_scene = 3
    
    if split_option == 2 and not st.session_state.sample_text:
        st.warning("샘플 학습 기반 분리를 사용하려면 STEP 1에서 샘플 파일을 업로드하세요.")
    
    st.markdown("---")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.button("🚀 스토리보드 초안 생성", use_container_width=True, type="primary"):
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            try:
                status_text.text("장면을 분리하고 있습니다...")
                progress_bar.progress(20)
                
                text_to_split = st.session_state.final_text or st.session_state.original_text
                
                if split_option == 1:
                    scenes = split_scenes_by_topic(text_to_split)
                elif split_option == 2:
                    if st.session_state.sample_text:
                        scenes = split_scenes_by_sample(text_to_split, st.session_state.sample_text)
                    else:
                        st.error("샘플 텍스트가 없습니다. 다른 옵션을 선택하세요.")
                        scenes = []
                else:
                    scenes = split_scenes_by_rule(text_to_split, sentences_per_scene)
                
                progress_bar.progress(70)
                status_text.text("장면 분리 완료!")
                
                st.session_state.scenes = [create_scene(text) for text in scenes]
                if st.session_state.scenes:
                    st.session_state.selected_scene_id = st.session_state.scenes[0]['id']
                
                progress_bar.progress(100)
                status_text.text(f"✓ 총 {len(scenes)}개 장면이 생성되었습니다!")
                
                st.success(f"스토리보드 초안이 생성되었습니다! ({len(scenes)}개 장면)")
                
            except Exception as e:
                st.error(f"생성 오류: {str(e)}")
                progress_bar.empty()
                status_text.empty()
    
    st.markdown("---")
    col_prev, col_spacer, col_next = st.columns([1, 6, 1])
    with col_prev:
        if st.button("← 이전", use_container_width=True):
            st.session_state.current_step = 2
            st.rerun()
    with col_next:
        can_proceed = len(st.session_state.scenes) > 0
        if st.button("다음 단계 →", disabled=not can_proceed, use_container_width=True):
            st.session_state.current_step = 4
            st.rerun()


def parse_pptx_scenes(pptx_bytes: bytes) -> list[dict]:
    """Parse PPTX file and extract script text and page number from each slide.
    
    Returns list of dicts with 'script' and 'number' keys.
    The 'number' is captured (including placeholder text) but will be overwritten by auto-renumbering.
    
    Identifies:
    - Page number: matches pattern like "01_001" or exact placeholder "넘버 넣는 곳"
    - Script text: longest non-number text content
    """
    from pptx import Presentation
    import re
    
    prs = Presentation(io.BytesIO(pptx_bytes))
    parsed_slides = []
    
    number_placeholders = ["넘버 넣는 곳", "넘버넣는곳"]
    script_placeholders = ["스크립트 넣는 곳", "스크립트넣는곳"]
    
    page_num_pattern = re.compile(r'^\d{1,3}_\d{1,3}$')
    
    for slide in prs.slides:
        slide_data = {'script': '', 'number': ''}
        candidate_texts = []
        
        for shape in slide.shapes:
            if not hasattr(shape, "text") or not shape.text.strip():
                continue
            
            text = shape.text.strip()
            
            if page_num_pattern.match(text):
                slide_data['number'] = text
                continue
            
            if text in number_placeholders:
                slide_data['number'] = text
                continue
            
            if text in script_placeholders:
                continue
            
            if hasattr(shape, "text_frame"):
                full_text = ""
                for paragraph in shape.text_frame.paragraphs:
                    para_text = "".join(run.text for run in paragraph.runs)
                    if para_text.strip():
                        full_text += para_text + "\n"
                if full_text.strip():
                    candidate_texts.append(full_text.strip())
        
        if candidate_texts:
            slide_data['script'] = max(candidate_texts, key=len)
        
        if slide_data['script']:
            parsed_slides.append(slide_data)
    
    return parsed_slides


def render_step4():
    """STEP 4: Storyboard Review and Scene Management."""
    st.header("🖼️ STEP 4: 스토리보드 검수 및 구조 수정")
    
    scenes = st.session_state.scenes
    selected_id = st.session_state.get('selected_scene_id')
    
    if scenes and (not selected_id or not any(s['id'] == selected_id for s in scenes)):
        st.session_state.selected_scene_id = scenes[0]['id']
        selected_id = scenes[0]['id']
    
    def get_selected_index():
        for idx, s in enumerate(st.session_state.scenes):
            if s['id'] == st.session_state.selected_scene_id:
                return idx
        return 0
    
    col_left, col_right = st.columns([1, 2])
    
    with col_left:
        total_scenes = len(scenes)
        st.subheader(f"장면 관리 (총 {total_scenes}개)")
        
        if st.button("➕ 새 장면 추가", use_container_width=True):
            selected_idx = get_selected_index()
            insert_pos = selected_idx + 1 if scenes else 0
            new_scene = create_scene("새 장면 텍스트를 입력하세요.")
            st.session_state.scenes.insert(insert_pos, new_scene)
            st.session_state.selected_scene_id = new_scene['id']
            st.rerun()
        
        st.markdown("---")
        st.markdown("**장면 목록**")
        
        st.markdown("""
        <style>
        .scene-list-container {
            max-height: 400px;
            overflow-y: auto;
            padding-right: 5px;
        }
        </style>
        """, unsafe_allow_html=True)
        
        scene_list_container = st.container(height=400)
        with scene_list_container:
            for idx, scene in enumerate(scenes):
                page_num = f"{st.session_state.chapter_num}_{idx+1:03d}"
                scene_id = scene['id']
                
                is_selected = (scene_id == selected_id)
                btn_style = "primary" if is_selected else "secondary"
                
                if st.button(
                    f"📄 {page_num}",
                    key=f"select_{scene_id}",
                    use_container_width=True,
                    type=btn_style
                ):
                    st.session_state.selected_scene_id = scene_id
                    st.rerun()
    
    with col_right:
        st.subheader("장면 편집")
        
        if scenes and selected_id:
            selected_idx = get_selected_index()
            selected_scene = scenes[selected_idx]
            
            page_num = f"{st.session_state.chapter_num}_{selected_idx+1:03d}"
            st.markdown(f"**현재 편집 중: 장면 {page_num}**")
            
            editor_key = f"scene_editor_{selected_id}"
            edited_text = st.text_area(
                "장면 텍스트",
                value=selected_scene['text'],
                height=300,
                key=editor_key,
                label_visibility="collapsed"
            )
            
            if edited_text != selected_scene['text']:
                st.session_state.scenes[selected_idx]['text'] = edited_text
            
            scene_id_to_delete = selected_id
            
            if st.button("🗑️ 이 장면 삭제", use_container_width=True, type="secondary", key=f"delete_{selected_id}"):
                if len(scenes) > 1:
                    st.session_state.scenes = [s for s in st.session_state.scenes if s['id'] != scene_id_to_delete]
                    
                    if st.session_state.scenes:
                        new_idx = min(selected_idx, len(st.session_state.scenes) - 1)
                        st.session_state.selected_scene_id = st.session_state.scenes[new_idx]['id']
                    st.rerun()
                else:
                    st.warning("최소 1개의 장면이 필요합니다.")
        
        st.markdown("---")
        st.subheader("외부 수정 후 재업로드")
        
        st.caption("💡 편집한 텍스트를 PPT에 반영하려면 먼저 다른 장면을 클릭하거나 Enter를 눌러 저장한 후 다운로드하세요.")
        
        if st.session_state.sb_template_bytes and st.session_state.scenes:
            scene_texts = get_scene_texts(st.session_state.scenes)
            pptx_bytes = generate_storyboard_pptx(
                st.session_state.sb_template_bytes,
                scene_texts,
                st.session_state.chapter_num
            )
            st.download_button(
                "📥 현재 스토리보드 PPT 다운로드",
                data=pptx_bytes,
                file_name=f"storyboard_{st.session_state.chapter_num}_draft.pptx",
                mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                use_container_width=True
            )
        
        uploaded_ppt = st.file_uploader(
            "수정된 PPT 파일 재업로드",
            type=['pptx'],
            key="reupload_ppt"
        )
        
        last_processed = st.session_state.get('last_processed_pptx_name')
        
        if uploaded_ppt and uploaded_ppt.name != last_processed:
            try:
                pptx_bytes = uploaded_ppt.read()
                parsed_slides = parse_pptx_scenes(pptx_bytes)
                
                if parsed_slides:
                    st.session_state.parsed_slide_data = parsed_slides
                    
                    new_scenes = [create_scene(slide['script']) for slide in parsed_slides]
                    st.session_state.scenes = new_scenes
                    if new_scenes:
                        st.session_state.selected_scene_id = new_scenes[0]['id']
                    
                    st.session_state.last_processed_pptx_name = uploaded_ppt.name
                    
                    st.success(f"✓ PPTX에서 {len(new_scenes)}개 장면을 추출했습니다. 자동 재넘버링이 적용됩니다.")
                    st.rerun()
                else:
                    st.warning("PPTX에서 장면 텍스트를 찾을 수 없습니다.")
            except Exception as e:
                st.error(f"PPTX 파싱 오류: {str(e)}")
        elif uploaded_ppt and uploaded_ppt.name == last_processed:
            st.info(f"✓ '{uploaded_ppt.name}' 파일이 이미 적용되었습니다.")
    
    st.markdown("---")
    st.subheader("자동 넘버링 미리보기")
    
    scene_texts = get_scene_texts(st.session_state.scenes)
    numbered_scenes = update_page_numbers(scene_texts, st.session_state.chapter_num)
    
    preview_cols = st.columns(min(5, len(numbered_scenes)))
    for idx, scene_info in enumerate(numbered_scenes[:5]):
        with preview_cols[idx]:
            st.markdown(f"**{scene_info['page_num']}**")
            st.caption(scene_info['text'][:50] + "..." if len(scene_info['text']) > 50 else scene_info['text'])
    
    if len(numbered_scenes) > 5:
        st.caption(f"... 외 {len(numbered_scenes) - 5}개 장면")
    
    st.markdown("---")
    col_prev, col_spacer, col_next = st.columns([1, 6, 1])
    with col_prev:
        if st.button("← 이전", use_container_width=True):
            st.session_state.current_step = 3
            st.rerun()
    with col_next:
        if st.button("다음 단계 →", use_container_width=True):
            st.session_state.current_step = 5
            st.rerun()


def render_step5():
    """STEP 5: Final Download."""
    st.header("⬇️ STEP 5: 최종 결과물 다운로드")
    
    scene_texts = get_scene_texts(st.session_state.scenes)
    
    st.success(f"🎉 총 {len(scene_texts)}개 장면의 스토리보드가 준비되었습니다!")
    
    st.subheader("다운로드 형식 선택")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("### 📊 스토리보드")
        st.markdown("완성된 스토리보드 PPT 파일")
        
        if st.session_state.sb_template_bytes and scene_texts:
            pptx_bytes = generate_storyboard_pptx(
                st.session_state.sb_template_bytes,
                scene_texts,
                st.session_state.chapter_num
            )
            st.download_button(
                "📥 스토리보드 (PPTX)",
                data=pptx_bytes,
                file_name=f"storyboard_{st.session_state.chapter_num}_final.pptx",
                mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                use_container_width=True,
                type="primary"
            )
        else:
            st.warning("스토리보드 템플릿이 필요합니다")
    
    with col2:
        st.markdown("### 📝 스크립트")
        st.markdown("텍스트 스크립트 파일")
        
        if scene_texts:
            docx_bytes = generate_script_docx(scene_texts, st.session_state.chapter_num)
            st.download_button(
                "📥 스크립트 (DOCX)",
                data=docx_bytes,
                file_name=f"script_{st.session_state.chapter_num}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True
            )
            
            txt_bytes = generate_script_txt(scene_texts, st.session_state.chapter_num)
            st.download_button(
                "📥 스크립트 (TXT)",
                data=txt_bytes,
                file_name=f"script_{st.session_state.chapter_num}.txt",
                mime="text/plain",
                use_container_width=True
            )
    
    with col3:
        st.markdown("### 🎬 촬영용 스크립트")
        st.markdown("촬영 현장용 PPT 파일")
        
        if st.session_state.script_template_bytes and scene_texts:
            script_pptx_bytes = generate_script_pptx(
                st.session_state.script_template_bytes,
                scene_texts,
                st.session_state.chapter_num
            )
            st.download_button(
                "📥 촬영 스크립트 (PPTX)",
                data=script_pptx_bytes,
                file_name=f"shooting_script_{st.session_state.chapter_num}.pptx",
                mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                use_container_width=True
            )
        else:
            st.warning("촬영 스크립트 템플릿이 필요합니다")
    
    st.markdown("---")
    
    st.subheader("프로젝트 요약")
    
    summary_col1, summary_col2 = st.columns(2)
    with summary_col1:
        st.metric("차시 번호", st.session_state.chapter_num)
        st.metric("총 장면 수", len(st.session_state.scenes))
    with summary_col2:
        split_method = {
            1: "정보량/주제 기반 (AI)",
            2: "샘플 학습 기반 (AI)",
            3: "규칙 기반(2~5문장 단위)"
        }.get(st.session_state.split_option, "알 수 없음")
        st.metric("장면 분리 방식", split_method)
    
    st.markdown("---")
    
    col_prev, col_spacer, col_new = st.columns([1, 5, 2])
    with col_prev:
        if st.button("← 이전", use_container_width=True):
            st.session_state.current_step = 4
            st.rerun()
    with col_new:
        if st.button("🔄 새 프로젝트 시작", use_container_width=True):
            for key in list(st.session_state.keys()):
                if key not in ['sb_template_bytes', 'script_template_bytes']:
                    del st.session_state[key]
            st.session_state.current_step = 1
            st.rerun()


def main():
    """Main application entry point."""
    init_session_state()
    
    st.title("📚 이러닝 스토리보드 자동 생성 시스템")
    st.caption("AI 기반 스크립트 분할 및 템플릿 적용")
    
    render_step_indicator()
    
    step_renderers = {
        1: render_step1,
        2: render_step2,
        3: render_step3,
        4: render_step4,
        5: render_step5
    }
    
    current_step = st.session_state.current_step
    if current_step in step_renderers:
        step_renderers[current_step]()


if __name__ == "__main__":
    main()
