from __future__ import annotations

import textwrap
from datetime import datetime
from pathlib import Path
from typing import Optional

import gradio as gr
import speech_recognition as sr
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont


OUTPUT_DIR = Path("artifacts")
OUTPUT_DIR.mkdir(exist_ok=True)


GRADE_STYLE = {
    "一年级": "句子短、重复关键提醒、口语化",
    "二年级": "句子适中、增加简单因果关系",
    "三年级": "加入角色心理变化与行为后果",
    "四年级": "可以加入隐喻和更完整的冲突转折",
    "五年级": "加入反思与自我约束的表达",
    "六年级": "加入规则意识、长期目标和自我管理",
}


def build_story(name: str, topic: str, grade: str, minutes: int) -> str:
    style = GRADE_STYLE.get(grade, "语言清晰、积极鼓励")
    paragraph_count = max(3, min(8, minutes + 1))

    intro = (
        f"在一个阳光暖暖的下午，{name}背着小书包回到家。"
        f"今天，{name}遇到了一个小挑战：{topic}。"
    )

    body_parts = []
    for i in range(1, paragraph_count - 1):
        body_parts.append(
            f"第{i}个小片段里，{name}本来想按老习惯来，可是想起老师说过："
            f"‘每一次小选择，都会让你变成更好的自己。’"
            f"于是{name}先停下来深呼吸三次，再做更健康的决定。"
        )

    ending = (
        f"晚上，{name}把今天的变化写进成长记录本：‘我可以慢慢做到{topic}。’"
        "从那天起，ta每天都进步一点点，变成了更自律、更快乐的小朋友。"
    )

    story = "\n\n".join([intro, *body_parts, ending])
    guide = f"\n\n【生成参数】年级={grade}；建议风格={style}；目标时长≈{minutes}分钟。"
    return textwrap.fill(story + guide, width=36)


def transcribe_topic_from_audio(audio_file: Optional[str]) -> tuple[str, str]:
    if not audio_file:
        return "", "⚠️ 请先录音或上传语音文件。"

    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(audio_file) as source:
            audio_data = recognizer.record(source)
        text = recognizer.recognize_google(audio_data, language="zh-CN").strip()
        if not text:
            return "", "⚠️ 语音识别结果为空，请重试。"
        return text, "✅ 已将语音识别结果填入“教育点”。"
    except sr.UnknownValueError:
        return "", "⚠️ 没有识别到清晰语音，请靠近麦克风并重试。"
    except sr.RequestError:
        return "", "⚠️ 语音识别服务暂不可用（可能是网络限制）。"
    except ValueError:
        return "", "⚠️ 音频格式不受支持，请上传 WAV/FLAC/AIFF。"
    except Exception:
        return "", "⚠️ 语音识别失败，请更换音频后重试。"


def generate_audio(story: str) -> Optional[str]:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file = OUTPUT_DIR / f"story_{timestamp}.mp3"

    try:
        tts = gTTS(text=story, lang="zh-CN")
        tts.save(str(out_file))
        return str(out_file)
    except Exception:
        return None


def generate_picturebook_cover(name: str, topic: str) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file = OUTPUT_DIR / f"cover_{timestamp}.png"

    img = Image.new("RGB", (1024, 1024), (255, 244, 214))
    draw = ImageDraw.Draw(img)

    draw.rectangle((80, 120, 944, 904), fill=(255, 232, 173), outline=(240, 180, 80), width=6)
    draw.ellipse((180, 280, 420, 520), fill=(255, 200, 160), outline=(220, 130, 120), width=4)
    draw.rectangle((520, 300, 840, 520), fill=(180, 220, 255), outline=(110, 160, 220), width=4)

    title = "暖心成长故事"
    subtitle = f"主角：{name}\n主题：{topic}"

    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 52)
        sub_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 36)
    except Exception:
        font = ImageFont.load_default()
        sub_font = ImageFont.load_default()

    draw.text((220, 160), title, fill=(120, 70, 20), font=font)
    draw.multiline_text((220, 620), subtitle, fill=(95, 55, 30), font=sub_font, spacing=12)

    img.save(out_file)
    return str(out_file)


def generate(name: str, topic: str, grade: str, minutes: int, with_image: bool):
    normalized_name = name.strip() or "小朋友"
    normalized_topic = topic.strip() or "自律成长"

    story = build_story(name=normalized_name, topic=normalized_topic, grade=grade, minutes=minutes)
    audio_file = generate_audio(story)
    image_file = generate_picturebook_cover(normalized_name, normalized_topic) if with_image else None

    tips = []
    if audio_file is None:
        tips.append("⚠️ 当前环境未成功生成音频（可能是网络或TTS依赖限制）。")
    if with_image and image_file:
        tips.append("✅ 已生成绘本风格配图。")

    extra_msg = "\n".join(tips)
    story_output = story + (f"\n\n{extra_msg}" if extra_msg else "")
    return story_output, audio_file, image_file


with gr.Blocks(title="儿童教育故事生成器") as demo:
    gr.Markdown("## 🎧 儿童教育故事生成器\n输入孩子信息与教育主题，自动生成可朗读故事。")

    with gr.Row():
        name = gr.Textbox(label="小朋友名字", value="乐乐")
        topic = gr.Textbox(label="教育点", value="少吃零食")

    with gr.Accordion("🎙️ 语音输入教育点", open=False):
        topic_audio = gr.Audio(label="录音或上传语音", type="filepath", sources=["microphone", "upload"])
        transcribe_btn = gr.Button("识别语音并填入教育点")
        transcribe_msg = gr.Textbox(label="识别状态", interactive=False)

    with gr.Row():
        grade = gr.Dropdown(choices=list(GRADE_STYLE.keys()), value="三年级", label="年级")
        minutes = gr.Slider(1, 8, value=3, step=1, label="时长（分钟）")

    with_image = gr.Checkbox(label="生成绘本风格配图", value=True)
    run_btn = gr.Button("生成故事")

    story_out = gr.Textbox(label="故事文本", lines=16)
    audio_out = gr.Audio(label="故事音频", type="filepath")
    image_out = gr.Image(label="绘本配图", type="filepath")

    transcribe_btn.click(
        fn=transcribe_topic_from_audio,
        inputs=[topic_audio],
        outputs=[topic, transcribe_msg],
    )

    run_btn.click(
        fn=generate,
        inputs=[name, topic, grade, minutes, with_image],
        outputs=[story_out, audio_out, image_out],
    )


if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860)
