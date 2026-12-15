"""Render Indic captions with real OpenType shaping, even without Pillow Raqm."""
from functools import lru_cache
from pathlib import Path
import re
import unicodedata

from PIL import Image, ImageFont, features

DEVANAGARI_FONT_NAME = 'Noto Sans Devanagari'
_FONT_PATH = Path(__file__).resolve().parent / 'assets' / 'fonts' / 'NotoSansDevanagari.ttf'
_DEVANAGARI = re.compile(r'[\u0900-\u097f\ua8e0-\ua8ff\U00011b00-\U00011b5f]')


def contains_devanagari(text):
    return bool(_DEVANAGARI.search(text))


def devanagari_font_path():
    if not _FONT_PATH.is_file():
        raise ValueError('Hindi caption font is missing. Restore assets/fonts/NotoSansDevanagari.ttf from StoryHunter.')
    return _FONT_PATH


def caption_layout(text):
    return {'language':'hi'} if contains_devanagari(text) else {}


def _script(char):
    if contains_devanagari(char):
        return 'Deva'
    if unicodedata.category(char).startswith('L'):
        return 'Latn'
    return None


def _script_runs(text):
    # Both supported scripts are LTR. Keep spaces and joiners with their
    # surrounding text; shape Latin and Devanagari with different OpenType scripts.
    script=next((script for c in text if (script:=_script(c))), 'Latn')
    start=0
    for i,c in enumerate(text):
        current=_script(c)
        if current is not None and current!=script:
            yield script,text[start:i]
            start,script=i,current
    if start<len(text):
        yield script,text[start:]


@lru_cache(maxsize=1)
def _font_bytes():
    return devanagari_font_path().read_bytes()


class _HarfBuzzFont:
    def __init__(self,size,bold):
        try:
            import freetype
            import uharfbuzz as hb
        except (ImportError,RuntimeError,OSError) as e:
            raise ValueError('Hindi captions need HarfBuzz and FreeType. Install the updated requirements.txt.') from e

        self.hb,self.ft=hb,freetype
        self.font=hb.Font(hb.Face(_font_bytes()))
        self.font.scale=(size*64,size*64)
        hb.ot_font_set_funcs(self.font)
        self.font.set_variations({'wdth':100,'wght':700 if bold else 400})
        self.face=freetype.Face(str(devanagari_font_path()))
        self.face.set_var_design_coords([700 if bold else 400,100])
        self.face.set_pixel_sizes(0,size)
        self.ascent=round(self.face.size.ascender/64)

    def _glyphs(self,text):
        for script,run in _script_runs(text):
            buf=self.hb.Buffer()
            buf.add_str(run)
            buf.direction='ltr'
            buf.script=script
            buf.language='hi' if script=='Deva' else 'en'
            self.hb.shape(self.font,buf)
            yield from zip(buf.glyph_infos,buf.glyph_positions)

    def width(self,text):
        return sum(pos.x_advance for _,pos in self._glyphs(text))/64

    def draw(self,image,xy,text,fill):
        x,y=xy
        pen=0
        for info,pos in self._glyphs(text):
            self.face.load_glyph(info.codepoint,self.ft.FT_LOAD_RENDER|self.ft.FT_LOAD_TARGET_NORMAL)
            glyph=self.face.glyph
            bitmap=glyph.bitmap
            if bitmap.width and bitmap.rows:
                mask=Image.frombytes('L',(bitmap.width,bitmap.rows),bytes(bitmap.buffer),'raw','L',
                                     abs(bitmap.pitch),1 if bitmap.pitch>0 else -1)
                left=x+round((pen+pos.x_offset)/64)+glyph.bitmap_left
                top=y+self.ascent-round(pos.y_offset/64)-glyph.bitmap_top
                image.paste(fill,(left,top,left+bitmap.width,top+bitmap.rows),mask)
            pen+=pos.x_advance


def caption_font(text, size, *, bold=False):
    if not contains_devanagari(text):
        try:
            return ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf',size)
        except OSError:
            font=ImageFont.truetype(str(devanagari_font_path()),size)
            if bold:
                font.set_variation_by_name('Bold')
            return font
    if not features.check_feature('raqm'):
        return _HarfBuzzFont(size,bold)
    font=ImageFont.truetype(str(devanagari_font_path()),size,layout_engine=ImageFont.Layout.RAQM)
    if bold:
        font.set_variation_by_name('Bold')
    return font


def measure_caption(draw,text,font,**layout):
    return font.width(text) if isinstance(font,_HarfBuzzFont) else draw.textlength(text,font=font,**layout)


def draw_caption(image,draw,xy,text,font,*,fill,**layout):
    if isinstance(font,_HarfBuzzFont):
        font.draw(image,xy,text,fill)
    else:
        draw.text(xy,text,font=font,fill=fill,**layout)
