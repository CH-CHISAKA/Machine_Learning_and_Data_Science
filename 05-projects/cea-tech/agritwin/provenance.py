"""Where every number comes from. Each value shown in the dashboard carries one of these kinds."""

from __future__ import annotations

from enum import Enum


class Kind(str, Enum):
    DATA = "data"               # real public data: FAOSTAT yields, World Bank population, ERA5 weather
    REFERENCE = "reference"     # published value with a citation (FAO-56, FAO-33, water footprints)
    ASSUMPTION = "assumption"   # a stated value chosen for this project
    COMPUTED = "computed"       # a simple algorithm applied to real data (trend, crop water need, heat days)
    PREDICTED = "predicted"     # output of a machine-learning model
    SIMULATED = "simulated"     # output of the season twin


LABELS = {
    Kind.DATA: "Real data",
    Kind.REFERENCE: "Published reference",
    Kind.ASSUMPTION: "Assumption",
    Kind.COMPUTED: "Calculated",
    Kind.PREDICTED: "Computer forecast",
    Kind.SIMULATED: "Simulation",
}

DESCRIPTIONS = {
    Kind.DATA: "Observed values from a public dataset.",
    Kind.REFERENCE: "Taken from a cited agricultural source.",
    Kind.ASSUMPTION: "A stated value chosen for this project, not a measurement.",
    Kind.COMPUTED: "A transparent formula applied to real data.",
    Kind.PREDICTED: "Estimated by a model trained on past data and tested on later years.",
    Kind.SIMULATED: "Produced by the season twin from real weather and the crop parameters.",
}
