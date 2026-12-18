from dataclasses import dataclass, field, asdict

CRITICAL = "critical"
WARNING = "warning"
INFO = "info"


@dataclass
class Issue:
    level: str
    file: str
    item: str
    message: str

    def to_dict(self):
        return asdict(self)


@dataclass
class Change:
    file: str
    sheet: str
    cell: str
    item: str
    field: str
    old: object
    new: object
    source: str
    formula: str | None = None

    def to_dict(self):
        return asdict(self)


@dataclass
class Collector:
    issues: list = field(default_factory=list)

    def add(self, level, file, item, message):
        self.issues.append(Issue(level, file, item, message))

    def critical(self, file, item, message):
        self.add(CRITICAL, file, item, message)

    def warning(self, file, item, message):
        self.add(WARNING, file, item, message)

    def info(self, file, item, message):
        self.add(INFO, file, item, message)

    @property
    def has_critical(self):
        return any(i.level == CRITICAL for i in self.issues)
