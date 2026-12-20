from dataclasses import dataclass, field
from typing import override

from suplaper.gui import Gui
from suplaper.model import Model
from suplaper.storage import Storage
from suplaper.text import Text
from suplaper.workflow import Workflow


# Web Master coordinates contracts without knowing their transport or implementation.
@dataclass(frozen=True)
class Master(Workflow):
    collection: Workflow
    storage: Storage
    model: Model
    gui: Gui
    text: Text = field(kw_only=True)

    @override
    def run(self) -> None:
        self.collection.run()
        for paper in self.storage.papers():
            identity = paper.identity()
            if not self.storage.ready(identity):
                try:
                    text = self.text.content(paper)
                    self.storage.retain(
                        identity, text
                    )
                    self.storage.complete(
                        identity,
                        self.model.analysis(text)
                    )
                except (OSError, ValueError) as exception:
                    self.storage.fail(
                        identity,
                        str(exception)
                    )
                    continue
            self.gui.publish(identity)
