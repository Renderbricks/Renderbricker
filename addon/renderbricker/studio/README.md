# White Home Studio – the studio light of the Look „White Home Studio“

`white_home_studio_4k.exr`: the HDRI „White Home Studio“ from Poly Haven (https://polyhaven.com/a/white_home_studio),
licence **CC0** (public domain) – free to use and to ship, no attribution required; we name the source all the same.

Made from Poly Haven's 16K master (`white_home_studio_16k.exr`, md5 bb544aa2ad652065ecf03b976a419425) scaled to
4096 × 2048 in Blender, half float, DWAB compression (3.6 MB). Measured 16.10.2026: it gives the same light as the
lossless version (sphere mean 0.8990, brightest 0.1 % 48.15 in both).

Renderbricker's Render Camera (`rbcore/studio.py`) packs it into a file when *Studio* is chosen, so the file renders on other computers too. Renderbricks Dev ships the same file (`stage.py`); a file that holds Dev's packed copy uses that one.
