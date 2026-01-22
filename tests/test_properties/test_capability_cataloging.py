"""Property-based tests for capability cataloging completeness."""

import shutil
import tempfile

from datetime import datetime
from hypothesis import given, settings, strategies as st

from meta_learning.discovery import CapabilityDiscoveryEngine
from meta_learning.discovery.types import Capability, CapabilityType
from meta_learning.core import TaskAnalysis
from meta_learning.core.types import AlgorithmType, Domain


@st.composite
def capability_strategy(draw):
    """Generate random capabilities for cataloging tests."""
    capability_id = f"cap_{draw(st.integers(min_value=1, max_value=100000))}"
    name = draw(
        st.text(
            min_size=5,
            max_size=20,
            alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Pc")),
        )
    )
    capability_type = draw(st.sampled_from(list(CapabilityType)))
    domains = draw(
        st.lists(
            st.sampled_from(list(Domain)),
            min_size=1,
            max_size=3,
            unique=True,
        )
    )
    domain_values = [domain.value for domain in domains]

    return Capability(
        id=capability_id,
        name=name,
        capability_type=capability_type,
        description=f"Capability {name}",
        source_behaviors=[],
        performance_characteristics={
            "average_delta": draw(st.floats(min_value=-0.5, max_value=0.5)),
            "average_confidence": draw(st.floats(min_value=0.0, max_value=1.0)),
        },
        domain_applicability=domain_values,
        transferability_score=draw(st.floats(min_value=0.0, max_value=1.0)),
        validation_results=[],
        discovered_at=draw(
            st.datetimes(min_value=datetime(2020, 1, 1), max_value=datetime(2030, 1, 1))
        ),
    )


class TestCapabilityCatalogingProperties:
    """Property-based tests for capability cataloging."""

    def _create_fresh_engine(self):
        temp_dir = tempfile.mkdtemp()
        engine = CapabilityDiscoveryEngine(
            {
                "catalog_storage_path": temp_dir,
                "catalog_search_limit": 100,
                "recommendation_count": 5,
            }
        )
        return engine, temp_dir

    @given(
        capabilities=st.lists(
            capability_strategy(),
            min_size=1,
            max_size=8,
            unique_by=lambda capability: capability.id,
        )
    )
    @settings(max_examples=50, deadline=None)
    def test_capability_cataloging_completeness_property(self, capabilities):
        """
        Property 35+: Capability Cataloging Completeness
        All discovered capabilities must be cataloged and searchable.
        """
        engine, temp_dir = self._create_fresh_engine()

        try:
            for capability in capabilities:
                engine.catalog_capability(capability, {"source": "property_test"})

            all_entries = engine.search_capabilities({})
            assert len(all_entries) == len(
                capabilities
            ), "All capabilities should be cataloged"

            sample_domain = capabilities[0].domain_applicability[0]
            domain_results = engine.search_capabilities({"domain": sample_domain})
            assert all(
                sample_domain in entry.capability.domain_applicability
                for entry in domain_results
            ), "Search results should respect domain filter"

            analysis = TaskAnalysis(
                task_id="test_task",
                complexity_score=0.5,
                recommended_algorithms=[AlgorithmType.SUPERVISED],
                estimated_resources={},
                success_probability=0.8,
                task_domain=Domain(sample_domain),
            )
            recommendations = engine.recommend_capabilities_for_task(analysis)
            assert len(recommendations) <= engine.recommendation_count

            catalog_ids = {entry.capability.id for entry in all_entries}
            assert all(
                recommendation.capability_id in catalog_ids
                for recommendation in recommendations
            ), "Recommendations should refer to cataloged capabilities"

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
