"""What ffprobe would say about a media file, read with PyAV (in the sandbox's .venv) so nothing needs an ffprobe program:
the imageio-ffmpeg build setup falls back to (a Mac without Homebrew's ffmpeg) has ffmpeg only."""
import av


def text(path):
    """Like `ffprobe -show_entries stream=codec_type,width,height,r_frame_rate:format=duration -of default=nw=1`: a line
    key=value per field, each stream's fields in turn, then the duration in seconds."""
    lines = []
    with av.open(str(path)) as c:
        for s in c.streams:
            lines.append(f"codec_type={s.type}")
            if s.type == "video":
                cc = s.codec_context
                lines += [f"width={cc.width}", f"height={cc.height}"]
            rate = (s.base_rate or s.average_rate) if s.type == "video" else None   # ffprobe's r_frame_rate; sound has none here
            if rate:
                lines.append(f"r_frame_rate={rate.numerator}/{rate.denominator}")
        if c.duration is not None:
            lines.append(f"duration={c.duration / av.time_base:.6f}")
    return "\n".join(lines) + "\n"


def size(path):
    """The first video stream's 'WxH', or '' when there is none (a sound)."""
    with av.open(str(path)) as c:
        v = next((s for s in c.streams if s.type == "video"), None)
        return f"{v.codec_context.width}x{v.codec_context.height}" if v else ""


def format_tags(path):
    """The container's metadata tags, as ffprobe's format_tags lists them."""
    with av.open(str(path)) as c:
        return dict(c.metadata)
