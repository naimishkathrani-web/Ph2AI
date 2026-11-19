"""PCM helpers. Python 3.11/3.12 required for stateful audioop resampling."""
import audioop


class Resampler:
    def __init__(self, source, target):
        self.source, self.target, self.state = source, target, None

    def convert(self, pcm):
        if len(pcm) % 2:
            raise ValueError('PCM must contain whole 16-bit samples')
        if self.source == self.target:
            return pcm
        output, self.state = audioop.ratecv(pcm, 2, 1, self.source, self.target, self.state)
        return output


def apply_fade(pcm: bytes, ramp_samples: int = 40) -> bytes:
    """Apply a short cosine fade-in and fade-out to prevent boundary click artifacts."""
    if len(pcm) < ramp_samples * 4:
        return pcm
    import math
    import struct

    num_samples = len(pcm) // 2
    samples = list(struct.unpack(f"<{num_samples}h", pcm))
    # Fade in
    for i in range(ramp_samples):
        factor = 0.5 * (1.0 - math.cos(math.pi * i / ramp_samples))
        samples[i] = int(samples[i] * factor)
    # Fade out
    for i in range(ramp_samples):
        idx = num_samples - 1 - i
        factor = 0.5 * (1.0 - math.cos(math.pi * i / ramp_samples))
        samples[idx] = int(samples[idx] * factor)
    return struct.pack(f"<{num_samples}h", *samples)


def chunks(pcm, sample_rate):
    # 200 ms chunks meet Exotel's 3200-byte minimum at 8 kHz.
    size = sample_rate * 2 // 5
    ramp_samples = min(40, size // 8)
    for index in range(0, len(pcm), size):
        chunk = pcm[index:index + size]
        if len(chunk) < size:
            # Fade out the final chunk smoothly before padding
            chunk = apply_fade(chunk, ramp_samples=min(ramp_samples, len(chunk) // 4))
            chunk = chunk.ljust(size, b'\0')
        yield chunk
