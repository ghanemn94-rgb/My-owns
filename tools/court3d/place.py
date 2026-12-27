"""ملعب ومضرب ولاعبين ثلاثي أبعاد، منها صور الملعب ولقطات "المفروض" ومباراة النموذج. التطبيق نفسه ما يحتاج هالمجلد.

التجهيز، في بيئة لحالها (Python 3.13) ومجلد برا المشروع (PADEL_3D، والأصل ~/.cache/grow-padel/3d):
  pip install bpy==5.3.1 numpy scipy opencv-python-headless onnxruntime torch
  mpfb/            إضافة MPFB2 مفكوكة (جسم MakeHuman)
  motionbert.onnx  نموذج MotionBERT، نسخة 243 لقطة

الترتيب:
  python data.py <مجلد labels>          بيانات PadelTracker100، من بيئة التطبيق
  node art.js                           وجه المضرب والشعار
  python prep.py 0 1 2 …                حركة مباراة النموذج، وبـ F أو M لحركات "المفروض"
  python fit.py 4 F:<رقم>:<من>:<إلى>:0123:<اسم>    الجسم والمضرب على الحركة
  python moves.py 1000 14 0 1           لقطات "المفروض"، وبعدها python moves.py ship
  PART=clip python match.py 1 10 0 1    لقطات مباراة النموذج
  python pictures.py court 1 80         صور الموقع
"""

import os
from pathlib import Path

HOME = Path(os.environ.get("PADEL_3D", Path.home() / ".cache/grow-padel/3d"))
(HOME / "w").mkdir(parents=True, exist_ok=True)
os.chdir(HOME)
