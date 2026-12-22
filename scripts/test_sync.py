#!/usr/bin/env python3
"""Unit tests for HydroLab publication deduplication, linking, and override protection."""

import unittest

from sync_publications import (
    SourceStats,
    harvest_crossref_fallback,
    merge_and_deduplicate,
    normalize_doi,
    titles_fuzzy_match,
)

SAMPLE_MEMBERS = [
    {
        "slug": "nikitas-mylopoulos",
        "name": "Nikitas Mylopoulos",
        "name_variants": ["N. Mylopoulos", "Nikitas Mylopoulos"],
    },
    {
        "slug": "lampros-vasiliades",
        "name": "Lampros Vasiliades",
        "name_variants": ["L. Vasiliades", "Lampros Vasiliades"],
    },
    {
        "slug": "aikaterini-lyra",
        "name": "Aikaterini Lyra",
        "name_variants": ["A. Lyra", "Aikaterini Lyra"],
    },
]


class SyncPublicationsTests(unittest.TestCase):
    def test_doi_normalization(self) -> None:
        self.assertEqual(normalize_doi("https://doi.org/10.3390/W11061201 "), "10.3390/w11061201")
        self.assertEqual(normalize_doi("http://dx.doi.org/10.1007/s11269-022-03123-4."), "10.1007/s11269-022-03123-4")
        self.assertEqual(normalize_doi("doi: 10.1016/j.jhydrol.2024.130001"), "10.1016/j.jhydrol.2024.130001")

    def test_fuzzy_title_year_matching(self) -> None:
        self.assertTrue(
            titles_fuzzy_match(
                "Climatic Modeling of Seawater Intrusion in Coastal Aquifers: Understanding Climate Change Impacts",
                2024,
                "Climatic modeling of seawater intrusion in coastal aquifers – understanding the climate change impacts",
                2024,
            )
        )
        self.assertFalse(
            titles_fuzzy_match(
                "Flood Risk Assessment in Thessaly",
                2024,
                "Flood Risk Assessment in Thessaly",
                2020,
            )
        )

    def test_deduplication_and_multi_author_linking(self) -> None:
        existing = [
            {
                "id": "2024-coastal-aquifer-manual",
                "title": "Climatic Modeling of Seawater Intrusion in Coastal Aquifers",
                "authors": ["Aikaterini Lyra"],
                "memberSlugs": ["aikaterini-lyra"],
                "year": 2024,
                "venue": "Hydrology",
                "type": "journal",
                "doi": "10.3390/hydrology11040049",
                "pdfUrl": "https://hydrolab.civ.uth.gr/pdfs/lyra2024.pdf",
                "featured": True,
                "projectIds": ["snf-nitrate-groundwater"],
                "topics": ["Groundwater & Water Quality"],
            }
        ]
        harvested = [
            {
                "title": "Climatic Modeling of Seawater Intrusion in Coastal Aquifers",
                "authors": ["Aikaterini Lyra", "Lampros Vasiliades", "Nikitas Mylopoulos"],
                "memberSlugs": ["lampros-vasiliades"],
                "year": 2024,
                "venue": "Hydrology",
                "type": "journal",
                "doi": "https://doi.org/10.3390/HYDROLOGY11040049",
                "pdfUrl": "",
                "featured": False,
                "projectIds": [],
                "source": "openalex",
            },
            {
                # Duplicate without DOI, slight punctuation difference
                "title": "Climatic modeling of seawater intrusion in coastal aquifers.",
                "authors": ["N. Mylopoulos"],
                "memberSlugs": ["nikitas-mylopoulos"],
                "year": 2024,
                "venue": "Hydrology",
                "type": "journal",
                "doi": "",
                "source": "google_scholar",
            },
        ]

        merged, diff = merge_and_deduplicate(existing, harvested, SAMPLE_MEMBERS, {"overrides": {}, "exclude_ids": []})
        self.assertEqual(len(merged), 1)
        self.assertEqual(len(diff["added"]), 0)
        pub = merged[0]
        # Preserved manual fields and ID
        self.assertEqual(pub["id"], "2024-coastal-aquifer-manual")
        self.assertTrue(pub["featured"])
        self.assertEqual(pub["pdfUrl"], "https://hydrolab.civ.uth.gr/pdfs/lyra2024.pdf")
        self.assertEqual(pub["projectIds"], ["snf-nitrate-groundwater"])
        # Linked to ALL 3 lab members
        self.assertEqual(set(pub["memberSlugs"]), {"aikaterini-lyra", "lampros-vasiliades", "nikitas-mylopoulos"})

    def test_manual_overrides_and_exclusions(self) -> None:
        harvested = [
            {
                "title": "Valid HydroLab Paper on Urban Flood Resilience",
                "authors": ["Lampros Vasiliades"],
                "memberSlugs": ["lampros-vasiliades"],
                "year": 2025,
                "venue": "Water",
                "type": "journal",
                "doi": "10.3390/w17010001",
                "source": "orcid",
            },
            {
                "title": "Unrelated Medical Paper False Positive",
                "authors": ["Some Author"],
                "memberSlugs": [],
                "year": 2025,
                "venue": "Medical Journal",
                "type": "journal",
                "doi": "10.1000/exclude-me",
                "source": "openalex",
            },
        ]
        overrides = {
            "overrides": {
                "10.3390/w17010001": {
                    "featured": True,
                    "projectIds": ["urban-flood-resilience-2024"],
                    "topics": ["Floods & Extremes"],
                }
            },
            "exclude_ids": ["10.1000/exclude-me"],
        }

        merged, diff = merge_and_deduplicate([], harvested, SAMPLE_MEMBERS, overrides)
        self.assertEqual(len(merged), 1)
        self.assertEqual(len(diff["added"]), 1)
        self.assertTrue(merged[0]["featured"])
        self.assertEqual(merged[0]["projectIds"], ["urban-flood-resilience-2024"])

    def test_crossref_name_fallback_disabled(self) -> None:
        stats = SourceStats("Crossref Name Fallback")
        results = harvest_crossref_fallback(SAMPLE_MEMBERS, set(), stats)
        self.assertEqual(results, [])
        self.assertIn("disabled", stats.status)


if __name__ == "__main__":
    unittest.main()
