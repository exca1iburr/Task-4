import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App.jsx";
import * as api from "../services/api.js";

vi.mock("../services/api.js");

const MOCK_CATALOGUE_INFO = {
  catalogue_tracks: 600,
  feature_names: ["tempo", "energy", "acousticness"],
  genres: [
    { tag: "alt-rock", count: 25 },
    { tag: "indie", count: 20 },
  ],
  total_genres: 2,
  missing_from_dataset: ["mood_tags", "album_artwork_url"],
};

const MOCK_TRACK = {
  track_id: "track_nude",
  title: "Nude",
  artists: "Radiohead",
  primary_artist: "Radiohead",
  album: "In Rainbows",
  genre_tags: ["alt-rock"],
  popularity: 72,
  duration_ms: 255000,
  explicit: false,
  external_url: "https://open.spotify.com/track/track_nude",
};

const MOCK_ANALYSIS = {
  track_ids: ["track_nude"],
  tracks: [{ ...MOCK_TRACK, key: 4, mode: 0, features: { tempo: 120, energy: 0.35, acousticness: 0.78 } }],
  aggregated_profile: {
    raw_mean: { tempo: 120, energy: 0.35, acousticness: 0.78 },
    tag_frequencies: { "alt-rock": 1.0 },
  },
  available_features: {
    tempo: { label: "Tempo", unit: "BPM", min_bound: 0, max_bound: 250, step: 1, observed_std: 30 },
    energy: { label: "Energy", unit: "0-1 scale", min_bound: 0, max_bound: 1, step: 0.01, observed_std: 0.25 },
    acousticness: { label: "Acousticness", unit: "0-1 scale", min_bound: 0, max_bound: 1, step: 0.01, observed_std: 0.3 },
  },
};

const MOCK_RECOMMENDATIONS = {
  discovery_level: "balanced",
  total_candidates_after_filters: 599,
  feedback_applied: false,
  warnings: [],
  feedback_state: { by_track: {}, saved_ids: [] },
  recommendations: [
    {
      rank: 1,
      track_id: "track_rec_1",
      title: "Motion Picture Echo",
      artists: "Glass Harbor",
      primary_artist: "Glass Harbor",
      album: "Harbor",
      genre_tags: ["alt-rock", "indie"],
      matching_tags: ["alt-rock"],
      match_score: 0.842,
      external_url: "https://open.spotify.com/track/track_rec_1",
      duration_ms: 210000,
      explanation: "Matches your steered preference for higher energy (0.62 vs. 0.35 ref), while staying close on acousticness (0.76 vs. target 0.78).",
      feature_breakdown: [
        { feature: "energy", label: "Energy", unit: "0-1 scale", candidate_value: 0.62, reference_value: 0.35, target_value: 0.65, weight: 2.0, status: "shifted_as_requested" },
      ],
    },
  ],
};

describe("TuneMatch App user flow", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.getCatalogueInfo.mockResolvedValue(MOCK_CATALOGUE_INFO);
    api.getFeedbackState.mockResolvedValue({ by_track: {}, saved_ids: [] });
    api.getSavedTracks.mockResolvedValue({ count: 0, saved: [] });
  });

  it("supports searching, adding a seed, analysing features, and generating recommendations", async () => {
    api.searchSongs.mockResolvedValue({ query: "nude", count: 1, results: [MOCK_TRACK] });
    api.analyseTracks.mockResolvedValue(MOCK_ANALYSIS);
    api.getRecommendations.mockResolvedValue(MOCK_RECOMMENDATIONS);

    render(<App />);

    const searchInput = await screen.findByLabelText(/search songs by title or artist/i);
    fireEvent.change(searchInput, { target: { value: "nude" } });
    fireEvent.click(screen.getByRole("button", { name: /^search$/i }));

    await screen.findByText("Nude");
    fireEvent.click(screen.getByRole("button", { name: /^add$/i }));

    const continueBtn = screen.getByRole("button", { name: /analyse & steer preferences/i });
    expect(continueBtn).toBeEnabled();
    fireEvent.click(continueBtn);

    await screen.findByText(/1\. Steer Numerical Features/i);
    expect(screen.getByText(/Dataset transparency/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /generate recommendations/i }));

    await screen.findByText("Motion Picture Echo");
    expect(screen.getByText(/84\.2%/)).toBeInTheDocument();
    expect(screen.getByText(/System Similarity Score/i)).toBeInTheDocument();
  });

  it("shows a clear message and MusicBrainz fallback results when local search has no match", async () => {
    api.searchSongs.mockResolvedValue({
      query: "unknownsong",
      count: 0,
      results: [],
      external_count: 1,
      external_results: [
        {
          track_id: "mb:ext-1",
          mbid: "ext-1",
          source: "musicbrainz",
          has_audio_features: false,
          title: "Rare Track",
          artists: "Underground Band",
          album: "Demo EP",
          genre_tags: ["post-rock"],
          duration_ms: 300000,
          external_url: "https://musicbrainz.org/recording/ext-1",
        },
      ],
      message: "No exact match for 'unknownsong' in the local catalogue. Showing MusicBrainz metadata matches.",
    });

    render(<App />);
    const searchInput = await screen.findByLabelText(/search songs by title or artist/i);
    fireEvent.change(searchInput, { target: { value: "unknownsong" } });
    fireEvent.click(screen.getByRole("button", { name: /^search$/i }));

    await screen.findByText(/Showing MusicBrainz metadata matches/i);
    expect(screen.getByText("Rare Track")).toBeInTheDocument();
    expect(screen.getByText("MusicBrainz Metadata")).toBeInTheDocument();
  });
});
