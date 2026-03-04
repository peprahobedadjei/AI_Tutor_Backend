import json
import os
import tempfile
import subprocess
from PIL import Image, ImageDraw, ImageFont
try:
    from moviepy import ImageClip, concatenate_videoclips  # moviepy v2.x
except ImportError:
    from moviepy.editor import ImageClip, concatenate_videoclips  # moviepy v1.x
from services.llm import generate_video_script

def generate_explainer_video(explanation: str, topic: str, duration: int = 15) -> str:
    """
    Generate a short explainer video from an AI explanation.
    Returns: path to generated .mp4 file
    """
    # Step 1: Generate script via LLM
    raw_script = generate_video_script(explanation, topic, duration)

    try:
        script = json.loads(raw_script)
    except json.JSONDecodeError:
        # Fallback simple script
        script = {
            "title": topic,
            "scenes": [
                {"text": topic, "duration": 3},
                {"text": explanation[:60] + "...", "duration": duration - 3}
            ]
        }

    # Step 2: Create video frames
    output_dir = tempfile.mkdtemp()
    clips = []

    for i, scene in enumerate(script.get("scenes", [])):
        img_path = os.path.join(output_dir, f"scene_{i}.png")
        _create_scene_image(
            text=scene["text"],
            title=script.get("title", topic),
            output_path=img_path,
            scene_num=i,
            total_scenes=len(script["scenes"])
        )
        clip = ImageClip(img_path).with_duration(scene.get("duration", 3))
        clips.append(clip)

    # Step 3: Combine clips
    if not clips:
        raise ValueError("No scenes generated")

    final = concatenate_videoclips(clips, method="compose")
    output_path = os.path.join(output_dir, "explainer.mp4")
    final.write_videofile(
        output_path,
        fps=24,
        codec="libx264",
        audio=False,
        logger=None
    )

    return output_path


def _create_scene_image(text: str, title: str, output_path: str,
                        scene_num: int, total_scenes: int):
    """Create a single scene image (1280x720)"""
    W, H = 1280, 720

    # Color palette
    bg_colors = ["#1a1a2e", "#16213e", "#0f3460", "#533483"]
    bg_color = bg_colors[scene_num % len(bg_colors)]

    img = Image.new("RGB", (W, H), bg_color)
    draw = ImageDraw.Draw(img)

    # Try to use a system font, fall back to default
    try:
        title_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)
        body_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 52)
        small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
    except Exception:
        title_font = ImageFont.load_default()
        body_font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    # Title bar at top
    draw.rectangle([0, 0, W, 80], fill="#e94560")
    draw.text((40, 20), title[:50], font=title_font, fill="white")

    # Progress dots
    for i in range(total_scenes):
        x = W - 40 - (total_scenes - i) * 25
        color = "white" if i == scene_num else "#666"
        draw.ellipse([x, 30, x + 15, 45], fill=color)

    # Main text (centered, word-wrapped)
    words = text.split()
    lines = []
    current = []
    for word in words:
        current.append(word)
        if len(" ".join(current)) > 28:
            lines.append(" ".join(current[:-1]))
            current = [word]
    if current:
        lines.append(" ".join(current))

    total_h = len(lines) * 70
    start_y = (H - total_h) // 2

    for j, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=body_font)
        text_w = bbox[2] - bbox[0]
        draw.text(((W - text_w) // 2, start_y + j * 70), line,
                  font=body_font, fill="white")

    # Footer
    draw.text((40, H - 40), "AI Tutor", font=small_font, fill="#aaaaaa")

    img.save(output_path, "PNG")