"""No-weight storyboard export shared by Gradio and the secure MCP connector."""
from engines.storybook_engine import render_board, scene_caption
from modules.audio_sub import write_srt
from modules.project_manager import output_file, save_project

def export_storybook(board, caption_descriptions=True, burn=True, progress=None):
    # Validate before saving or commencing a potentially long CPU render.
    from modules.validators import Storyboard
    board=Storyboard.model_validate(board)
    if len(board.scenes)>12 or sum(s.duration for s in board.scenes)>120:
        raise ValueError("CPU Storybook supports up to 12 scenes and 120 seconds; split longer projects.")
    pid=save_project(board)
    output=output_file("storybook",".mp4",pid)
    video,lengths=render_board(board,output,caption_descriptions,burn,progress)
    cues=[]; cursor=0.0
    for scene,length in zip(board.scenes,lengths):
        caption=scene_caption(scene,caption_descriptions)
        if caption:
            cues.append((cursor,cursor+length,caption))
        cursor+=length
    result=[video]
    if cues:
        result.append(write_srt(cues,output_file("storybook",".srt",pid)))
    board_file=output_file("storybook",".json",pid)
    board_file.write_text(board.model_dump_json(indent=2),encoding="utf-8")
    return (*result,str(board_file))
