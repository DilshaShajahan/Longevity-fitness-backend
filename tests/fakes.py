"""AI generators used to prove the provider is swappable via settings."""
from apps.ai.base import AIServiceError, SummaryGenerator


class FakeGenerator(SummaryGenerator):
    def generate_summary(self, snapshot):
        return f"FAKE SUMMARY for {snapshot.client_name}"


class FailingGenerator(SummaryGenerator):
    def generate_summary(self, snapshot):
        raise AIServiceError("provider down")


class NotAGenerator:  # does not implement the interface
    pass
