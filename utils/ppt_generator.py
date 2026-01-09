import io
import copy
from pptx import Presentation
from pptx.util import Inches, Pt
from docx import Document


def load_template(template_path: str):
    """Load a PowerPoint template file."""
    return Presentation(template_path)


def duplicate_slide(prs, slide):
    """Duplicate a slide in the presentation, preserving all formatting and content."""
    slide_layout = slide.slide_layout
    new_slide = prs.slides.add_slide(slide_layout)
    
    for shape in slide.shapes:
        el = shape.element
        new_el = copy.deepcopy(el)
        new_slide.shapes._spTree.insert_element_before(new_el, 'p:extLst')
    
    return new_slide


def find_and_replace_text_in_shape(shape, replacements: dict):
    """Find and replace text in a shape while preserving formatting."""
    if not hasattr(shape, "text_frame"):
        return
    
    for paragraph in shape.text_frame.paragraphs:
        for run in paragraph.runs:
            text_lower = run.text.lower()
            for search_terms, replacement in replacements.items():
                for term in search_terms:
                    if term in text_lower:
                        run.text = replacement
                        return True
    return False


def is_number_placeholder(text: str) -> bool:
    """Check if text indicates a page number placeholder."""
    text_lower = text.lower().strip()
    keywords = ["넘버 넣는 곳", "넘버넣는곳", "페이지 번호", "페이지번호", "page number", "no.", "번호"]
    return any(kw in text_lower for kw in keywords)


def is_script_placeholder(text: str) -> bool:
    """Check if text indicates a script content placeholder."""
    text_lower = text.lower().strip()
    keywords = ["스크립트 넣는 곳", "스크립트넣는곳", "스크립트", "script", "내용 넣는 곳", "내용"]
    return any(kw in text_lower for kw in keywords)


def generate_storyboard_pptx(
    template_bytes: bytes,
    scenes: list[str],
    chapter_num: str
) -> bytes:
    """Generate a storyboard PowerPoint file from template and scenes.
    
    Logic:
    1. Keep template slide UNMODIFIED
    2. For each scene: copy template -> insert text into copy
    3. Delete original template slide at the end
    """
    template_prs = Presentation(io.BytesIO(template_bytes))
    
    if len(template_prs.slides) == 0:
        for idx, scene_text in enumerate(scenes, 1):
            slide_layout = template_prs.slide_layouts[5] if len(template_prs.slide_layouts) > 5 else template_prs.slide_layouts[0]
            slide = template_prs.slides.add_slide(slide_layout)
            
            left = Inches(0.5)
            top = Inches(1)
            width = Inches(9)
            height = Inches(5)
            txBox = slide.shapes.add_textbox(left, top, width, height)
            tf = txBox.text_frame
            tf.text = scene_text
            
            page_num = f"{chapter_num}_{idx:03d}"
            num_box = slide.shapes.add_textbox(Inches(8.5), Inches(0.2), Inches(1), Inches(0.3))
            num_box.text_frame.text = page_num
    else:
        template_slide = template_prs.slides[0]
        template_slide_layout = template_slide.slide_layout
        
        script_shape_info = None
        page_num_shape_info = None
        
        for shape in template_slide.shapes:
            if hasattr(shape, "text"):
                shape_text = shape.text
                if is_script_placeholder(shape_text):
                    script_shape_info = {
                        'left': shape.left,
                        'top': shape.top,
                        'width': shape.width,
                        'height': shape.height
                    }
                if is_number_placeholder(shape_text):
                    page_num_shape_info = {
                        'left': shape.left,
                        'top': shape.top,
                        'width': shape.width,
                        'height': shape.height
                    }
        
        for idx, scene_text in enumerate(scenes, 1):
            new_slide = template_prs.slides.add_slide(template_slide_layout)
            
            for shape in template_slide.shapes:
                try:
                    el = shape.element
                    new_el = copy.deepcopy(el)
                    new_slide.shapes._spTree.insert_element_before(new_el, 'p:extLst')
                except Exception:
                    pass
            
            page_num = f"{chapter_num}_{idx:03d}"
            
            script_replaced = False
            page_replaced = False
            
            for shape in new_slide.shapes:
                if hasattr(shape, "text_frame"):
                    shape_text = shape.text
                    
                    if not script_replaced and is_script_placeholder(shape_text):
                        for paragraph in shape.text_frame.paragraphs:
                            for run in paragraph.runs:
                                run.text = ""
                            if paragraph.runs:
                                paragraph.runs[0].text = scene_text
                            else:
                                paragraph.text = scene_text
                        script_replaced = True
                    
                    if not page_replaced and is_number_placeholder(shape_text):
                        for paragraph in shape.text_frame.paragraphs:
                            for run in paragraph.runs:
                                run.text = ""
                            if paragraph.runs:
                                paragraph.runs[0].text = page_num
                            else:
                                paragraph.text = page_num
                        page_replaced = True
            
            if not script_replaced:
                if script_shape_info:
                    txBox = new_slide.shapes.add_textbox(
                        script_shape_info['left'],
                        script_shape_info['top'],
                        script_shape_info['width'],
                        script_shape_info['height']
                    )
                else:
                    txBox = new_slide.shapes.add_textbox(Inches(0.5), Inches(2), Inches(9), Inches(4))
                txBox.text_frame.text = scene_text
            
            if not page_replaced:
                if page_num_shape_info:
                    num_box = new_slide.shapes.add_textbox(
                        page_num_shape_info['left'],
                        page_num_shape_info['top'],
                        page_num_shape_info['width'],
                        page_num_shape_info['height']
                    )
                else:
                    num_box = new_slide.shapes.add_textbox(Inches(8), Inches(0.2), Inches(1.5), Inches(0.3))
                num_box.text_frame.text = page_num
        
        rId = template_prs.slides._sldIdLst[0].rId
        template_prs.part.drop_rel(rId)
        del template_prs.slides._sldIdLst[0]
    
    output_buffer = io.BytesIO()
    template_prs.save(output_buffer)
    output_buffer.seek(0)
    return output_buffer.getvalue()


def generate_script_pptx(
    template_bytes: bytes,
    scenes: list[str],
    chapter_num: str
) -> bytes:
    """Generate a shooting script PowerPoint file."""
    return generate_storyboard_pptx(template_bytes, scenes, chapter_num)


def generate_script_docx(scenes: list[str], chapter_num: str) -> bytes:
    """Generate a script Word document."""
    doc = Document()
    doc.add_heading(f'스크립트 - 차시 {chapter_num}', 0)
    
    for idx, scene_text in enumerate(scenes, 1):
        page_num = f"{chapter_num}_{idx:03d}"
        doc.add_heading(f'장면 {page_num}', level=1)
        doc.add_paragraph(scene_text)
        doc.add_paragraph('')
    
    output_buffer = io.BytesIO()
    doc.save(output_buffer)
    output_buffer.seek(0)
    return output_buffer.getvalue()


def generate_script_txt(scenes: list[str], chapter_num: str) -> bytes:
    """Generate a plain text script file."""
    lines = [f"스크립트 - 차시 {chapter_num}\n", "=" * 50 + "\n\n"]
    
    for idx, scene_text in enumerate(scenes, 1):
        page_num = f"{chapter_num}_{idx:03d}"
        lines.append(f"[장면 {page_num}]\n")
        lines.append(scene_text + "\n\n")
        lines.append("-" * 30 + "\n\n")
    
    return ''.join(lines).encode('utf-8')


def update_page_numbers(scenes: list[str], chapter_num: str) -> list[dict]:
    """Update page numbers for all scenes."""
    return [
        {
            "index": idx,
            "page_num": f"{chapter_num}_{idx:03d}",
            "text": scene
        }
        for idx, scene in enumerate(scenes, 1)
    ]
