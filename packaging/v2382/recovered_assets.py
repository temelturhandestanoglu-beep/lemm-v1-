"""Reuse the unchanged vendor assets from the sealed, pinned 2.3.8.1 delivery."""
import shutil


def bind(release):
    companion = release.companion
    original = companion.stage_assets

    def stage_assets(source, tree):
        # Retain the original official-archive route for independent rebuilds.
        if source.name != 'NeuralHub-NR' or source.parent.name != 'Ekler':
            return original(source, tree)
        previous = source.parent.parent
        release.verify_previous(previous)
        release.require(source.is_dir() and not source.is_symlink(), 'Recovered NVIDIA source is linked or missing')
        for name, expected in companion.ASSETS.items():
            release.require(companion.file_matches(source / name, expected),
                            'Recovered NVIDIA asset identity differs: ' + name)
        for name, expected in companion.ASSETS.items():
            target = tree / companion.EXTRAS / name
            target.parent.mkdir(parents=True, exist_ok=True)
            release.require(not target.exists() and not target.is_symlink(), 'Recovered NVIDIA target already exists')
            shutil.copyfile(source / name, target)
            release.require(companion.file_matches(target, expected),
                            'Copied NVIDIA asset identity differs: ' + name)

    companion.stage_assets = stage_assets
