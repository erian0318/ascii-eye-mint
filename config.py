import pathlib
try:
    import tomllib
except ModuleNotFoundError:          # Python < 3.11 (Mint 21)
    import tomli as tomllib


def load_config(path=None):
    path = pathlib.Path(path) if path else pathlib.Path(__file__).with_name("config.toml")
    with open(path, "rb") as f:
        return tomllib.load(f)
