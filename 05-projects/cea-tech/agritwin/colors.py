"""Identity colours shared by the dashboard, notebooks and paper (validated: adjacent pairs pass colour-vision checks).
Charts always label crops and countries as well, so colour is never the only cue."""

PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
CROP_COLORS = dict(zip(("maize", "beans", "potatoes", "tomatoes", "lettuce", "spinach"), PALETTE, strict=True))
COUNTRY_COLORS = dict(zip(("Kenya", "Uganda", "Tanzania", "Rwanda", "Ethiopia", "Burundi"), PALETTE, strict=True))
MODE_COLORS = {"rainfed": "#eb6834", "irrigated": "#2a78d6", "protected": "#1baf7a"}
