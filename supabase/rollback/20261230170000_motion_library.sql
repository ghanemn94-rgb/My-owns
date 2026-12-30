-- Removes the motion library tables only. The GLB files and the manifest (padel/motion/library.json) stay.
drop table if exists padel.motion_files, padel.motion_assets;
