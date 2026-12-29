# Dataset registry: padel computer vision (Database A)

Checked on 2026-12-29. Machine-readable copy: `dataset_manifest.json`. This is a rights review, not legal advice.

## الخلاصة

ما فيه ولا مجموعة بيانات جاهزة نستخدمها الحين لتدريب نموذج تجاري. الرخصة المكتوبة على الصفحة غالباً تغطي التصنيفات (labels) بس، وما تثبت إن صاحبها يملك الفيديو نفسه. أفضل طريق هو تصوير مباريات هواة بالجوال بموافقة مكتوبة من اللاعبين.

## Result

21 entries reviewed. **None is approved for ingestion.**

- **PadelTracker100** is the best open candidate, for its labels only. The paper itself says the match footage belongs to World Padel Tour. The licence on the labels allows commercial use, but the labels were made from that footage.
- **PadelVic** is the closest to our users because it shows an amateur match, but it is limited to research use.
- **Wavebreak** is the only source found that offers commercial terms, through a paid written agreement.
- **Roboflow** sets often carry CC BY 4.0, but none of the listings seen says where the images came from.

## How far this was checked

Entries marked "direct" were read at source on Zenodo, PubMed Central, Kaggle, Wavebreak or Hugging Face. "Mixed" means part was read at source. Roboflow blocks automated reading and PadelVic was read through search results only, so their sizes, counts and licences need one look in a normal browser. The `open_checks` field in the manifest lists what is left for each entry.

No dataset files were downloaded. For PadelTracker100, only the zip file lists were read.

## Overview

| Dataset | Footage | Licence on labels | Rights to the video | Phone relevance | Decision |
|---|---|---|---|---|---|
| [PadelTracker100 (v2, labels only)](https://zenodo.org/records/17020011) | professional broadcast | CC-BY-4.0 | third party owned | low | Hold: labels only |
| [PadelTracker100 (v1, includes match clips)](https://zenodo.org/records/14653706) | professional broadcast | CC-BY-4.0 | third party owned | low | Rejected |
| [Padel Hit Detection (Decorte et al., CVPRW 2024)](https://github.com/robbedec/datasets/tree/master/CVsports/Padel) | professional broadcast | none stated | third party owned | low | Blocked |
| [PadelVic](https://github.com/UPC-ViRVIG/PadelVic) | amateur multicamera | research only | restricted | high | Research only |
| [Wavebreak Padel Video Dataset](https://wavebreakmedia.com/datasets/padel-video/) | staged commercial | written agreement | requires contract | medium | Needs a contract |
| [Wavebreak Sports Video Dataset (DV06)](https://wavebreakmedia.com/datasets/sports-dv06/) | staged commercial | written agreement | requires contract | low | Needs a contract |
| [padel dataset (padel-ll7pp)](https://universe.roboflow.com/padel-ll7pp/padel-dataset) | unknown | CC-BY-4.0 | unresolved | unknown | Blocked |
| [Padel Ball Hit](https://universe.roboflow.com/sqqa/padel-ball-hit-2lmfn) | unknown | CC-BY-4.0 | unresolved | unknown | Blocked |
| [Padel Court Detection](https://universe.roboflow.com/joshs-workspace-p1aa0/padel-court-detection) | unknown | CC-BY-4.0 | unresolved | unknown | Blocked |
| [padel, specific key point](https://universe.roboflow.com/plaimaker/padel-specific-key-point) | unknown | CC-BY-4.0 | unresolved | unknown | Blocked |
| [Padel court key points](https://universe.roboflow.com/general-pmycw/padel-court-key-points) | unknown | CC-BY-4.0 | unresolved | unknown | Blocked |
| [Padel players](https://universe.roboflow.com/orelfactory/padel-players-xntdb) | unknown | CC-BY-4.0 | unresolved | unknown | Blocked |
| [Padel stroke classification](https://universe.roboflow.com/janiek/padel-yxkac) | unknown | CC-BY-4.0 | unresolved | unknown | Blocked |
| [Padel (padeltracking)](https://universe.roboflow.com/padeltracking/padel-aszsm) | unknown | unknown | unresolved | unknown | Blocked |
| [Padel-WPT-10videos](https://universe.roboflow.com/computer-vision-kv0zc/padel-wpt-10videos-rcxbc) | professional broadcast | unknown | unresolved | low | Blocked |
| [padel-ball-dataset](https://www.kaggle.com/datasets/ichimarugin/padel-ball-dataset) | unknown | Unknown (as listed) | third party owned | unknown | Rejected |
| [PadelTracker100 copy on Kaggle](https://www.kaggle.com/datasets/abhijeetkc00/padeltracker100) | professional broadcast | Unknown (as listed) | third party owned | low | Rejected |
| [padel-ball-yolo](https://www.kaggle.com/datasets/treverboston/padel-ball-yolo) | unknown | Unknown (as listed) | unresolved | unknown | Blocked |
| [Ace Padel](https://www.kaggle.com/datasets/seifox123/ace-padel) | unknown | Unknown (as listed) | unresolved | unknown | Blocked |
| [padelpose](https://huggingface.co/datasets/josmazna/padelpose) | unknown | none stated | unresolved | unknown | Blocked |
| [Padel shots from a wrist sensor](https://github.com/guillecartes/Padel-Shot-Classification-and-Dataset) | sensor | none stated | unresolved | none | Blocked |

## Broadcast and recreational footage

Evaluate these separately. A score on broadcast video says little about a phone video.

| Group | Datasets |
|---|---|
| professional broadcast | PadelTracker100 (v2, labels only), PadelTracker100 (v1, includes match clips), Padel Hit Detection (Decorte et al., CVPRW 2024), Padel-WPT-10videos, PadelTracker100 copy on Kaggle |
| amateur multicamera | PadelVic |
| staged commercial | Wavebreak Padel Video Dataset, Wavebreak Sports Video Dataset (DV06) |
| sensor | Padel shots from a wrist sensor |
| unknown | padel dataset (padel-ll7pp), Padel Ball Hit, Padel Court Detection, padel, specific key point, Padel court key points, Padel players, Padel stroke classification, Padel (padeltracking), padel-ball-dataset, padel-ball-yolo, Ace Padel, padelpose |

No dataset confirmed as recreational smartphone footage was found.

## Coverage by task

These datasets have relevant labels, or in Wavebreak's case are sold for that use. Being listed here is not permission to use them.

| Task | Datasets | Cleared for us |
|---|---|---|
| player detection | PadelTracker100 (v2, labels only), PadelTracker100 (v1, includes match clips), PadelVic, Wavebreak Padel Video Dataset, Wavebreak Sports Video Dataset (DV06), padel dataset (padel-ll7pp), Padel players, Padel (padeltracking), Padel-WPT-10videos | none |
| ball tracking | PadelTracker100 (v2, labels only), PadelTracker100 (v1, includes match clips), padel dataset (padel-ll7pp), Padel Ball Hit, Padel players, Padel (padeltracking), Padel-WPT-10videos, padel-ball-dataset, PadelTracker100 copy on Kaggle, padel-ball-yolo | none |
| racket detection | Padel players, Padel (padeltracking), Padel-WPT-10videos | none |
| pose estimation | PadelTracker100 (v2, labels only), PadelTracker100 (v1, includes match clips), PadelVic, PadelTracker100 copy on Kaggle, padelpose | none |
| court keypoints | Padel Court Detection, padel, specific key point, Padel court key points, Padel-WPT-10videos | none |
| shot classification | PadelTracker100 (v2, labels only), PadelTracker100 (v1, includes match clips), Wavebreak Padel Video Dataset, Padel Ball Hit, Padel stroke classification, PadelTracker100 copy on Kaggle, padelpose, Padel shots from a wrist sensor | none |
| contact events | PadelTracker100 (v2, labels only), PadelTracker100 (v1, includes match clips), Padel Hit Detection (Decorte et al., CVPRW 2024) | none |
| ball trajectories | PadelTracker100 (v2, labels only), PadelTracker100 (v1, includes match clips) | none |
| player trajectories | PadelTracker100 (v2, labels only), PadelTracker100 (v1, includes match clips), PadelVic | none |
| rally segmentation | Padel Hit Detection (Decorte et al., CVPRW 2024) | none |

## Details

### PadelTracker100 (v2, labels only)

`padeltracker100-v2` · **Hold: labels only** · evidence: direct

| Field | Value |
|---|---|
| Source | https://zenodo.org/records/17020011 |
| Provider | University of Oviedo and co-authors |
| Version | v2, DOI 10.5281/zenodo.17020011 |
| File size | 69.8 MB (labels.zip 69.7 MB, scripts.zip 2.6 kB, notebook) |
| Annotation format | COCO-style JSON (ball, pose), JSON (homography), CSV (shots) |
| Labels | ball position; player position; player pose; shot events: backhand, forehand, smash, serve, dropshot, other |
| Camera | Single fixed camera, broadcast footage |
| Resolution | 1920x1080 at 30 fps |
| Licence: labels | CC-BY-4.0. Licence read on the Zenodo record and in the paper. CC BY 4.0 permits commercial use and sharing of what the authors own. Rights stay unresolved because the labels were made from footage the authors do not own. |
| Licence: video or images | none granted. The paper says the original data belongs to World Padel Tour and describes the use of frames as being for research purposes. It names no permission from the owner. The two linked YouTube videos were private when checked on 2026-12-29. |
| Commercial training | labels: yes; media: no |
| Redistribution | labels: yes; media: no |
| Attribution | Credit the creator, link the licence, state changes (CC BY 4.0). Cite Bada-Nerin et al., Data in Brief 2026, DOI 10.1016/j.dib.2026.112546. |
| Limitations | No video in the download; Two matches, one venue, elite players; Pose and ball labels were made semi-automatically with models, then reviewed; Paper warns that results may not carry over to amateurs; No bandeja, vibora, volley or lob class; Describes identifiable athletes |
| Phone relevance | low. Elite players in broadcast footage, not a phone at an amateur court. |
| Next action | Already used in the app: at commit 1968faa, padel/benchmark/pro.json holds pro reference figures and a small shot-type model trained on these labels, and the sample-match movement comes from them too. Get a legal view before the app is sold, or replace these with our own data. Never fetch the match video. |
| Still to check | Legal view on labels derived from unlicensed footage; Personal-data view on athlete pose data |

### PadelTracker100 (v1, includes match clips)

`padeltracker100-v1` · **Rejected** · evidence: direct

| Field | Value |
|---|---|
| Source | https://zenodo.org/records/14653706 |
| Provider | University of Oviedo and co-authors |
| Version | v1, DOI 10.5281/zenodo.14653706 |
| File size | 7.14 GB (padel-data-labels.zip) |
| Annotation format | COCO-style JSON (ball, pose), CSV (shots) |
| Labels | same as v2 |
| Camera | Single fixed camera, broadcast footage |
| Resolution | 1920x1080 at 30 fps |
| Licence: labels | CC-BY-4.0. Use v2 for labels. |
| Licence: video or images | record tagged CC-BY-4.0. The zip's file list shows both match clips as MP4. The paper says that footage belongs to World Padel Tour, so the CC BY tag does not license it to us. |
| Commercial training | labels: yes; media: no |
| Redistribution | labels: yes; media: no |
| Attribution | Credit the creator, link the licence, state changes (CC BY 4.0). |
| Limitations | Contains third-party broadcast footage; Superseded by v2, which has no video |
| Phone relevance | low. Same footage as v2. |
| Next action | Do not download. |
| Still to check | nothing |

### Padel Hit Detection (Decorte et al., CVPRW 2024)

`decorte-padel-hits` · **Blocked** · evidence: mixed

| Field | Value |
|---|---|
| Source | https://github.com/robbedec/datasets/tree/master/CVsports/Padel |
| Provider | Ghent University / imec |
| Version | unversioned |
| File size | unknown (about 5 h 28 min of video) |
| Annotation format | CSV (hits), XLSX (hit assignments) |
| Labels | 2,377 hit times; 319 hits with the hitting player |
| Camera | Fixed broadcast camera |
| Resolution | unknown (a third party reports 25 fps, with sound) |
| Licence: labels | none stated. GitHub reports no licence for the repository, so no permission is given by default. |
| Licence: video or images | none stated. The paper says the matches were provided by Play Sports, a broadcaster. |
| Commercial training | labels: no; media: no |
| Redistribution | labels: no; media: no |
| Attribution | Cite the CVPRW 2024 paper. |
| Limitations | No licence; Broadcaster footage |
| Phone relevance | low. Broadcast view. |
| Next action | Ask the authors whether the hit labels alone can be licensed. |
| Still to check | Read the full README and paper for usage terms |

### PadelVic

`padelvic` · **Research only** · evidence: search index

| Field | Value |
|---|---|
| Source | https://github.com/UPC-ViRVIG/PadelVic |
| Provider | UPC ViRVIG, Barcelona |
| Version | unversioned |
| File size | unknown |
| Annotation format | XLSX (positions), JSON (poses), BVH (motion capture) |
| Labels | player positions; player poses; motion capture of one player; synthetic videos with ground truth |
| Camera | Several cameras around one court, plus synthetic views |
| Resolution | 4K on at least one camera; others unknown |
| Licence: labels | research only. README: research purposes only, with CC-BY-like licence details to follow. |
| Licence: video or images | research only. Same restriction. The CC BY notice on the paper covers the paper, not shown to cover the data. |
| Commercial training | labels: no; media: no |
| Redistribution | labels: no; media: no |
| Attribution | Cite the PadelVic paper (Padel Scientific Journal, 2024). |
| Limitations | One amateur match; Sample positions and poses come from a tracker the authors call not robust; No ball or shot labels found |
| Phone relevance | high. The only amateur match found. A third-party survey says some footage came from Galaxy and iPhone cameras; not confirmed. |
| Next action | Best one to ask for: email the UPC team for a commercial licence. |
| Still to check | Whether the final licence has been published; Camera list and consent of the players |

### Wavebreak Padel Video Dataset

`wavebreak-padel` · **Needs a contract** · evidence: direct

| Field | Value |
|---|---|
| Source | https://wavebreakmedia.com/datasets/padel-video/ |
| Provider | Wavebreak Media |
| Version | unknown |
| File size | about 250 clips of about 30 s (roughly 2 h, our estimate); bytes not stated |
| Annotation format | CSV metadata index; shot labels only as paid extra work |
| Labels | title; scene description; keywords; sport |
| Camera | unknown (produced stock footage) |
| Resolution | 4K at 24 to 30 fps |
| Licence: labels | written agreement. Terms are not published on the dataset page. |
| Licence: video or images | written agreement. Vendor says footage is rights-cleared with biometric model releases. That is the vendor's claim; the releases must be seen in the contract. |
| Commercial training | labels: by contract; media: by contract |
| Redistribution | labels: by contract; media: by contract |
| Attribution | Set by contract. |
| Limitations | Paid; price not published; Small; Staged footage may not look like real rallies; Vendor says shot labels are not confirmed in the existing clips |
| Phone relevance | medium. May include amateur-looking play, but filmed professionally. |
| Next action | Ask for a quote for a pilot, sample clips, releases and written AI-training terms. No purchase without the owner's approval. |
| Still to check | Price; Camera angles; Model releases; Whether trained models can be sold after the licence ends |

### Wavebreak Sports Video Dataset (DV06)

`wavebreak-dv06` · **Needs a contract** · evidence: search index

| Field | Value |
|---|---|
| Source | https://wavebreakmedia.com/datasets/sports-dv06/ |
| Provider | Wavebreak Media |
| Version | DV06 |
| File size | 3,000 videos, about 18.8 h, five sports; padel share unknown |
| Annotation format | Structured metadata and descriptive annotations |
| Labels | sport class; descriptions |
| Camera | unknown |
| Resolution | 4K, H.264 and ProRes |
| Licence: labels | written agreement |
| Licence: video or images | written agreement. Vendor says model releases are included. |
| Commercial training | labels: by contract; media: by contract |
| Redistribution | labels: by contract; media: by contract |
| Attribution | Set by contract. |
| Limitations | Mostly other sports; Paid |
| Phone relevance | low. Produced footage, mostly not padel. |
| Next action | Only consider if the padel-only set is too small. |
| Still to check | Number of padel clips; Price |

### padel dataset (padel-ll7pp)

`rf-padel-ll7pp` · **Blocked** · evidence: search index

| Field | Value |
|---|---|
| Source | https://universe.roboflow.com/padel-ll7pp/padel-dataset |
| Provider | Roboflow user 'padel' |
| Version | unknown |
| File size | 9,156 images; bytes unknown |
| Annotation format | Roboflow export (COCO, YOLO and others); project-native format not confirmed |
| Labels | ball; player |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | CC-BY-4.0. Licence is chosen by the uploader. |
| Licence: video or images | unknown. The uploader's licence does not prove they own the source footage. |
| Commercial training | labels: unresolved; media: unresolved |
| Redistribution | labels: unresolved; media: unresolved |
| Attribution | Credit the creator, link the licence, state changes (CC BY 4.0). |
| Limitations | No racket or court labels seen; Single images, not tracks; Origin of images not stated |
| Phone relevance | unknown. Camera and source of the images are not stated. |
| Next action | Ask the uploader where the images came from and for proof of rights. Otherwise do not use. |
| Still to check | Read the licence field on the project page (the site blocks automated reading); Confirm origin of the images; Confirm version, resolution and class list |

### Padel Ball Hit

`rf-sqqa-ball-hit` · **Blocked** · evidence: search index

| Field | Value |
|---|---|
| Source | https://universe.roboflow.com/sqqa/padel-ball-hit-2lmfn |
| Provider | Roboflow user SQQA |
| Version | unknown |
| File size | 9,900 images; bytes unknown |
| Annotation format | Roboflow export (COCO, YOLO and others); project-native format not confirmed |
| Labels | Bandeja; Bola; Contrapared; Globo; Golpe de derecha; Golpe de reves; Remate; Salida de pared; Saque; Volea de derecha; Volea de reves |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | CC-BY-4.0. Licence is chosen by the uploader. |
| Licence: video or images | unknown. The uploader's licence does not prove they own the source footage. |
| Commercial training | labels: unresolved; media: unresolved |
| Redistribution | labels: unresolved; media: unresolved |
| Attribution | Credit the creator, link the licence, state changes (CC BY 4.0). |
| Limitations | Origin of images not stated; Label quality unknown |
| Phone relevance | unknown. Camera and source of the images are not stated. |
| Next action | Ask the uploader where the images came from and for proof of rights. Otherwise do not use. |
| Still to check | Read the licence field on the project page (the site blocks automated reading); Confirm origin of the images; Confirm version, resolution and class list |

### Padel Court Detection

`rf-joshs-court` · **Blocked** · evidence: search index

| Field | Value |
|---|---|
| Source | https://universe.roboflow.com/joshs-workspace-p1aa0/padel-court-detection |
| Provider | Roboflow user Joshs Workspace |
| Version | unknown |
| File size | 656 images |
| Annotation format | Roboflow export (COCO, YOLO and others); project-native format not confirmed |
| Labels | court keypoints |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | CC-BY-4.0. Licence is chosen by the uploader. |
| Licence: video or images | unknown. The uploader's licence does not prove they own the source footage. |
| Commercial training | labels: unresolved; media: unresolved |
| Redistribution | labels: unresolved; media: unresolved |
| Attribution | Credit the creator, link the licence, state changes (CC BY 4.0). |
| Limitations | Origin of images not stated |
| Phone relevance | unknown. Camera and source of the images are not stated. |
| Next action | Ask the uploader where the images came from and for proof of rights. Otherwise do not use. |
| Still to check | Read the licence field on the project page (the site blocks automated reading); Confirm origin of the images; Confirm version, resolution and class list |

### padel, specific key point

`rf-plaimaker-keypoints` · **Blocked** · evidence: search index

| Field | Value |
|---|---|
| Source | https://universe.roboflow.com/plaimaker/padel-specific-key-point |
| Provider | Roboflow user Plaimaker |
| Version | unknown |
| File size | 501 images |
| Annotation format | Roboflow export (COCO, YOLO and others); project-native format not confirmed |
| Labels | court keypoints |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | CC-BY-4.0. Licence is chosen by the uploader. |
| Licence: video or images | unknown. The uploader's licence does not prove they own the source footage. |
| Commercial training | labels: unresolved; media: unresolved |
| Redistribution | labels: unresolved; media: unresolved |
| Attribution | Credit the creator, link the licence, state changes (CC BY 4.0). |
| Limitations | Origin of images not stated |
| Phone relevance | unknown. Camera and source of the images are not stated. |
| Next action | Ask the uploader where the images came from and for proof of rights. Otherwise do not use. |
| Still to check | Read the licence field on the project page (the site blocks automated reading); Confirm origin of the images; Confirm version, resolution and class list |

### Padel court key points

`rf-general-court` · **Blocked** · evidence: search index

| Field | Value |
|---|---|
| Source | https://universe.roboflow.com/general-pmycw/padel-court-key-points |
| Provider | Roboflow user general |
| Version | unknown |
| File size | 277 images |
| Annotation format | Roboflow export (COCO, YOLO and others); project-native format not confirmed |
| Labels | court corners |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | CC-BY-4.0. Licence is chosen by the uploader. |
| Licence: video or images | unknown. The uploader's licence does not prove they own the source footage. |
| Commercial training | labels: unresolved; media: unresolved |
| Redistribution | labels: unresolved; media: unresolved |
| Attribution | Credit the creator, link the licence, state changes (CC BY 4.0). |
| Limitations | Object-detection task, not true keypoints; Origin of images not stated |
| Phone relevance | unknown. Camera and source of the images are not stated. |
| Next action | Ask the uploader where the images came from and for proof of rights. Otherwise do not use. |
| Still to check | Read the licence field on the project page (the site blocks automated reading); Confirm origin of the images; Confirm version, resolution and class list |

### Padel players

`rf-orelfactory-players` · **Blocked** · evidence: search index

| Field | Value |
|---|---|
| Source | https://universe.roboflow.com/orelfactory/padel-players-xntdb |
| Provider | Roboflow user OrelFactory |
| Version | unknown |
| File size | 256 images |
| Annotation format | Roboflow export (COCO, YOLO and others); project-native format not confirmed |
| Labels | ball; player; racket |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | CC-BY-4.0. Licence is chosen by the uploader. |
| Licence: video or images | unknown. The uploader's licence does not prove they own the source footage. |
| Commercial training | labels: unresolved; media: unresolved |
| Redistribution | labels: unresolved; media: unresolved |
| Attribution | Credit the creator, link the licence, state changes (CC BY 4.0). |
| Limitations | Very small; Origin of images not stated |
| Phone relevance | unknown. Camera and source of the images are not stated. |
| Next action | Ask the uploader where the images came from and for proof of rights. Otherwise do not use. |
| Still to check | Read the licence field on the project page (the site blocks automated reading); Confirm origin of the images; Confirm version, resolution and class list |

### Padel stroke classification

`rf-janiek-strokes` · **Blocked** · evidence: search index

| Field | Value |
|---|---|
| Source | https://universe.roboflow.com/janiek/padel-yxkac |
| Provider | Roboflow user Janiek |
| Version | unknown |
| File size | 238 images |
| Annotation format | Roboflow export (COCO, YOLO and others); project-native format not confirmed |
| Labels | backhand; forehand; smash; no-stroke; unlabeled |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | CC-BY-4.0. Licence is chosen by the uploader. |
| Licence: video or images | unknown. The uploader's licence does not prove they own the source footage. |
| Commercial training | labels: unresolved; media: unresolved |
| Redistribution | labels: unresolved; media: unresolved |
| Attribution | Credit the creator, link the licence, state changes (CC BY 4.0). |
| Limitations | Very small; Single images |
| Phone relevance | unknown. Camera and source of the images are not stated. |
| Next action | Ask the uploader where the images came from and for proof of rights. Otherwise do not use. |
| Still to check | Read the licence field on the project page (the site blocks automated reading); Confirm origin of the images; Confirm version, resolution and class list |

### Padel (padeltracking)

`rf-padeltracking` · **Blocked** · evidence: search index

| Field | Value |
|---|---|
| Source | https://universe.roboflow.com/padeltracking/padel-aszsm |
| Provider | Roboflow user padeltracking |
| Version | unknown |
| File size | 105 images |
| Annotation format | Roboflow export (COCO, YOLO and others); project-native format not confirmed |
| Labels | ball; player; racket |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | unknown. Licence not seen. |
| Licence: video or images | unknown. The uploader's licence does not prove they own the source footage. |
| Commercial training | labels: unresolved; media: unresolved |
| Redistribution | labels: unresolved; media: unresolved |
| Attribution | unknown |
| Limitations | Very small; Licence not seen |
| Phone relevance | unknown. Camera and source of the images are not stated. |
| Next action | Ask the uploader where the images came from and for proof of rights. Otherwise do not use. |
| Still to check | Read the licence field on the project page (the site blocks automated reading); Confirm origin of the images; Confirm version, resolution and class list |

### Padel-WPT-10videos

`rf-wpt-10videos` · **Blocked** · evidence: search index

| Field | Value |
|---|---|
| Source | https://universe.roboflow.com/computer-vision-kv0zc/padel-wpt-10videos-rcxbc |
| Provider | Roboflow user Computer Vision |
| Version | unknown |
| File size | 1,545 images |
| Annotation format | Roboflow export (COCO, YOLO and others); project-native format not confirmed |
| Labels | ball; player; net; racket; serve line |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | unknown. Licence not seen. |
| Licence: video or images | unknown. The uploader's licence does not prove they own the source footage. |
| Commercial training | labels: unresolved; media: unresolved |
| Redistribution | labels: unresolved; media: unresolved |
| Attribution | unknown |
| Limitations | The name points to World Padel Tour footage; Several copies exist under other users |
| Phone relevance | low. Name suggests tour broadcast footage. |
| Next action | Ask the uploader where the images came from and for proof of rights. Otherwise do not use. |
| Still to check | Read the licence field on the project page (the site blocks automated reading); Confirm origin of the images; Confirm version, resolution and class list |

### padel-ball-dataset

`kaggle-ichimarugin` · **Rejected** · evidence: direct

| Field | Value |
|---|---|
| Source | https://www.kaggle.com/datasets/ichimarugin/padel-ball-dataset |
| Provider | Kaggle user ichimarugin |
| Version | v2 (2024-09-06) |
| File size | 20.75 GB |
| Annotation format | unknown |
| Labels | ball |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | Unknown (as listed) |
| Licence: video or images | none stated. Listed as built from YouTube videos. |
| Commercial training | labels: no; media: no |
| Redistribution | labels: no; media: no |
| Attribution | unknown |
| Limitations | Licence listed as Unknown; Built from YouTube videos |
| Phone relevance | unknown. Source videos not identified. |
| Next action | Do not download. |
| Still to check | nothing |

### PadelTracker100 copy on Kaggle

`kaggle-pt100-copy` · **Rejected** · evidence: direct

| Field | Value |
|---|---|
| Source | https://www.kaggle.com/datasets/abhijeetkc00/padeltracker100 |
| Provider | Kaggle user abhijeetkc00 |
| Version | v1 (2026-05-09) |
| File size | 7.47 GB |
| Annotation format | unknown |
| Labels | not described |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | Unknown (as listed) |
| Licence: video or images | Unknown (as listed). Same name and nearly the same size as PadelTracker100 v1, which contains the match clips. |
| Commercial training | labels: no; media: no |
| Redistribution | labels: no; media: no |
| Attribution | unknown |
| Limitations | Licence listed as Unknown; Same name and nearly the same size as PadelTracker100 v1, which contains the match clips. |
| Phone relevance | low. Broadcast footage. |
| Next action | Do not download. |
| Still to check | nothing |

### padel-ball-yolo

`kaggle-ball-yolo` · **Blocked** · evidence: direct

| Field | Value |
|---|---|
| Source | https://www.kaggle.com/datasets/treverboston/padel-ball-yolo |
| Provider | Kaggle user treverboston |
| Version | v1 (2026-07-29) |
| File size | 10.4 GB |
| Annotation format | unknown |
| Labels | not described |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | Unknown (as listed) |
| Licence: video or images | Unknown (as listed). No description and no source given. |
| Commercial training | labels: no; media: no |
| Redistribution | labels: no; media: no |
| Attribution | unknown |
| Limitations | Licence listed as Unknown; No description and no source given. |
| Phone relevance | unknown. Not described. |
| Next action | Do not use unless the uploader gives a licence and the source. |
| Still to check | nothing |

### Ace Padel

`kaggle-ace-padel` · **Blocked** · evidence: direct

| Field | Value |
|---|---|
| Source | https://www.kaggle.com/datasets/seifox123/ace-padel |
| Provider | Kaggle user seifox123 |
| Version | v2 (2026-10-11) |
| File size | 33.1 MB |
| Annotation format | unknown |
| Labels | not described |
| Camera | unknown |
| Resolution | unknown |
| Licence: labels | Unknown (as listed) |
| Licence: video or images | Unknown (as listed). No description, so we cannot tell what is inside. |
| Commercial training | labels: no; media: no |
| Redistribution | labels: no; media: no |
| Attribution | unknown |
| Limitations | Licence listed as Unknown; No description, so we cannot tell what is inside. |
| Phone relevance | unknown. Not described. |
| Next action | Ignore. |
| Still to check | nothing |

### padelpose

`hf-padelpose` · **Blocked** · evidence: direct

| Field | Value |
|---|---|
| Source | https://huggingface.co/datasets/josmazna/padelpose |
| Provider | Hugging Face user josmazna |
| Version | commit 1515783f27be63065568103152fc80f3906fa712 |
| File size | 77.9 MB, 302 files |
| Annotation format | Pickle files with MediaPipe pose results (33 landmarks) |
| Labels | forehand; backhand; forehand volley; backhand volley; bandeja; smash |
| Camera | unknown |
| Resolution | not applicable (no video) |
| Licence: labels | none stated. No licence in the README or metadata, so no permission is given by default. |
| Licence: video or images | not included. Source videos and consent are not described. |
| Commercial training | labels: no; media: no |
| Redistribution | labels: no; media: no |
| Attribution | unknown |
| Limitations | No licence; Pickle files can run code when opened; No player or camera details |
| Phone relevance | unknown. Camera not described. |
| Next action | Worth one message to the author: its classes match our first three shots. Ask for a licence and a safe format. |
| Still to check | Author's permission; Source of the videos |

### Padel shots from a wrist sensor

`guillecartes-imu` · **Blocked** · evidence: mixed

| Field | Value |
|---|---|
| Source | https://github.com/guillecartes/Padel-Shot-Classification-and-Dataset |
| Provider | Guillermo Cartes Dominguez and tutors |
| Version | unversioned |
| File size | unknown |
| Annotation format | CSV |
| Labels | 13 shot types, 2,328 strokes, 12 players |
| Camera | none (motion sensor, not video) |
| Resolution | not applicable |
| Licence: labels | none stated. GitHub reports no licence for the repository. |
| Licence: video or images | not applicable. No video. |
| Commercial training | labels: no; media: no |
| Redistribution | labels: no; media: no |
| Attribution | Cite the authors' paper. |
| Limitations | Not a vision dataset; Includes height, age and sex of players |
| Phone relevance | none. No camera data. |
| Next action | Not needed for MVP 1. Revisit only if watch data is added. |
| Still to check | nothing |

## Recommended path

1. **Record our own set.** Amateur matches filmed on phones, from the angles the app asks users for. Get written consent that names AI training and commercial use, and keep it separate from normal app consent, as the directive requires. Drafts are in `collection/`: the filming guide and the session log. The consent form is a separate document.
2. **Email UPC (PadelVic)** for a commercial licence, and the padelpose author for a licence.
3. **Ask Wavebreak for a quote** and sample clips. Buying needs the owner's approval.
4. **Decide on PadelTracker100 labels** after a legal view. The app already uses them for pro reference figures, a small shot-type model and the sample match (commit 1968faa), with the credit in its README.

## Rules for adding a dataset

- Record labels and media separately. They often have different owners.
- A public download, a licence tag or a "rights-cleared" claim is not proof that the uploader owns the footage.
- Never fetch match video from YouTube or a broadcaster to pair with labels.
- Never open pickle files from a dataset. They can run code.
- Do not mirror Roboflow Universe. Its default licence for new public sets allows commercial training but limits sharing the set to Universe, so check which licence each project uses.
- Do not commit datasets, video or player data to the app repository.
- Run `python3 tools/check_manifest.py` after every edit. Run it with `--gate <id> <annotations|media>` before any import; it refuses anything not fully cleared.

Importers and format converters are not written yet, because no dataset is cleared to import.

## Other sources used

- [Roboflow Platform Dataset License 1.0](https://roboflow.com/platform-dataset-license-1-0)
- [Roboflow: make a project public](https://docs.roboflow.com/datasets/manage/make-a-project-public)

## Added on 2026-12-29 (knowledge library work)

| Dataset | Licence | Decision |
|---|---|---|
| [Serve tactics in professional men's padel](https://zenodo.org/records/14035408) | CC BY-SA 4.0 | Imported as totals only, with credit. `tools/serve_dataset.py` checks the licence and the file hash, then counts. No player codes kept |
| [Top 50 WPT players](https://zenodo.org/records/4263268) | CC BY 4.0 | Not used: personal data, no coaching value |
| [WPT historical matches](https://zenodo.org/records/7860242) | CC BY 4.0 stated | Not used: collected from a website, rights unclear |
| [Termcat padel terms](https://huggingface.co/datasets/FrancophonIA/Termcat_Padel) | CC BY-ND | Not used: no changed versions allowed |
| [padel-rules-sft](https://huggingface.co/datasets/vevag/padel-rules-sft) | MIT stated | Not used: source of the text not stated |

Still true: **no dataset is cleared for training a model.** The serve file is a table, not video.
