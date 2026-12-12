import React, { useCallback, useEffect, useState } from "react";
import { Navbar } from "./components/Navbar";
import { HomePage } from "./pages/HomePage";
import { PreferenceEditorPage } from "./pages/PreferenceEditorPage";
import { RecommendationsPage } from "./pages/RecommendationsPage";
import { SavedPage } from "./pages/SavedPage";
import {
  analyseTracks,
  deleteSavedTrack,
  getCatalogueInfo,
  getFeedbackState,
  getRecommendations,
  getSavedTracks,
  sendFeedback,
} from "./services/api";

export default function App() {
  const [page, setPage] = useState("home");
  const [catalogueInfo, setCatalogueInfo] = useState(null);
  const [globalError, setGlobalError] = useState("");

  const [selectedSeeds, setSelectedSeeds] = useState([]);
  const [analysis, setAnalysis] = useState(null);
  const [isAnalysing, setIsAnalysing] = useState(false);

  const [targetValues, setTargetValues] = useState({});
  const [featureWeights, setFeatureWeights] = useState({});
  const [tagStates, setTagStates] = useState({});
  const [discoveryLevel, setDiscoveryLevel] = useState("balanced");
  const [limit, setLimit] = useState(10);
  const [excludeRefArtists, setExcludeRefArtists] = useState(false);
  const [excludeExplicit, setExcludeExplicit] = useState(false);
  const [useFeedback, setUseFeedback] = useState(true);

  const [recommendationResult, setRecommendationResult] = useState(null);
  const [isGenerating, setIsGenerating] = useState(false);

  const [feedbackState, setFeedbackState] = useState({ by_track: {}, saved_ids: [] });
  const [hiddenInView, setHiddenInView] = useState(new Set());
  const [savedTracks, setSavedTracks] = useState([]);
  const [isLoadingSaved, setIsLoadingSaved] = useState(false);

  const refreshSavedAndFeedback = useCallback(async () => {
    setIsLoadingSaved(true);
    try {
      const [fb, saved] = await Promise.all([getFeedbackState(), getSavedTracks()]);
      setFeedbackState(fb);
      setSavedTracks(saved.saved || []);
    } catch {
      // Backend might be starting up; individual calls will surface errors if triggered
    } finally {
      setIsLoadingSaved(false);
    }
  }, []);

  useEffect(() => {
    getCatalogueInfo()
      .then((info) => setCatalogueInfo(info))
      .catch((err) => setGlobalError(err.message || "Could not connect to TuneMatch backend."));
    refreshSavedAndFeedback();
  }, [refreshSavedAndFeedback]);

  const initializeEditorFromAnalysis = (data) => {
    const rawMean = data.aggregated_profile?.raw_mean || {};
    const initialTargets = {};
    const initialWeights = {};
    Object.keys(data.available_features || {}).forEach((feat) => {
      initialTargets[feat] = Number(rawMean[feat] ?? 0);
      initialWeights[feat] = 1.0;
    });
    setTargetValues(initialTargets);
    setFeatureWeights(initialWeights);
    setTagStates({});
  };

  const handleAddSeed = (track) => {
    setSelectedSeeds((prev) =>
      prev.some((item) => item.track_id === track.track_id) ? prev : [...prev, track]
    );
  };

  const handleRemoveSeed = (trackId) => {
    setSelectedSeeds((prev) => prev.filter((item) => item.track_id !== trackId));
  };

  const handleContinueToAnalysis = async () => {
    if (selectedSeeds.length === 0) return;
    setIsAnalysing(true);
    setGlobalError("");
    try {
      const externalSeeds = selectedSeeds.filter((s) => s.source === "musicbrainz");
      const data = await analyseTracks(
        selectedSeeds.map((s) => s.track_id),
        externalSeeds
      );
      setAnalysis(data);
      initializeEditorFromAnalysis(data);
      setPage("editor");
    } catch (err) {
      setGlobalError(err.message || "Failed to analyse selected songs.");
    } finally {
      setIsAnalysing(false);
    }
  };

  const handleDiscoveryChange = (nextLevel) => {
    setDiscoveryLevel(nextLevel);
    setExcludeRefArtists(nextLevel === "exploratory");
  };

  const handleGenerateRecommendations = async () => {
    if (!analysis) return;
    setIsGenerating(true);
    setGlobalError("");

    const preferredTags = [];
    const keptTags = [];
    const excludedTags = [];
    Object.entries(tagStates).forEach(([tag, state]) => {
      if (state === "prefer") preferredTags.push(tag);
      else if (state === "keep") keptTags.push(tag);
      else if (state === "exclude") excludedTags.push(tag);
    });

    try {
      const externalSeeds = selectedSeeds.filter((s) => s.source === "musicbrainz");
      const data = await getRecommendations({
        track_ids: analysis.track_ids,
        external_seeds: externalSeeds,
        target_values: targetValues,
        feature_weights: featureWeights,
        preferred_tags: preferredTags,
        kept_tags: keptTags,
        excluded_tags: excludedTags,
        discovery_level: discoveryLevel,
        limit,
        exclude_reference_artists: excludeRefArtists,
        exclude_explicit: excludeExplicit,
        use_feedback: useFeedback,
      });
      setRecommendationResult(data);
      if (data.feedback_state) setFeedbackState(data.feedback_state);
      setHiddenInView(new Set());
      setPage("results");
    } catch (err) {
      setGlobalError(err.message || "Failed to generate recommendations.");
    } finally {
      setIsGenerating(false);
    }
  };

  const handleFeedback = async (trackId, action) => {
    setGlobalError("");
    try {
      const res = await sendFeedback(trackId, action);
      if (res.feedback_state) setFeedbackState(res.feedback_state);
      if (action === "hide" || action === "dislike") {
        setHiddenInView((prev) => new Set([...prev, trackId]));
      }
      if (action === "save") {
        const saved = await getSavedTracks();
        setSavedTracks(saved.saved || []);
      }
    } catch (err) {
      setGlobalError(err.message || "Failed to save feedback.");
    }
  };

  const handleRemoveSaved = async (trackId) => {
    setGlobalError("");
    try {
      await deleteSavedTrack(trackId);
      setSavedTracks((prev) => prev.filter((item) => item.track_id !== trackId));
      setFeedbackState((prev) => ({
        ...prev,
        saved_ids: (prev.saved_ids || []).filter((id) => id !== trackId),
      }));
    } catch (err) {
      setGlobalError(err.message || "Failed to remove saved track.");
    }
  };

  return (
    <div className="app-shell">
      <Navbar
        currentPage={page}
        onNavigate={setPage}
        seedCount={selectedSeeds.length}
        hasAnalysis={Boolean(analysis)}
        hasRecommendations={Boolean(recommendationResult)}
        savedCount={savedTracks.length}
      />

      {globalError && <div className="alert alert-error">{globalError}</div>}

      {page === "home" && (
        <HomePage
          selectedSeeds={selectedSeeds}
          onAddSeed={handleAddSeed}
          onRemoveSeed={handleRemoveSeed}
          onContinue={handleContinueToAnalysis}
          catalogueCount={catalogueInfo?.catalogue_tracks}
          isAnalysing={isAnalysing}
        />
      )}

      {page === "editor" && analysis && (
        <PreferenceEditorPage
          analysis={analysis}
          catalogueInfo={catalogueInfo}
          targetValues={targetValues}
          featureWeights={featureWeights}
          tagStates={tagStates}
          discoveryLevel={discoveryLevel}
          limit={limit}
          excludeRefArtists={excludeRefArtists}
          excludeExplicit={excludeExplicit}
          useFeedback={useFeedback}
          isGenerating={isGenerating}
          onTargetChange={(feat, val) => setTargetValues((prev) => ({ ...prev, [feat]: val }))}
          onWeightChange={(feat, val) => setFeatureWeights((prev) => ({ ...prev, [feat]: val }))}
          onTagStateChange={(tag, state) =>
            setTagStates((prev) => {
              const next = { ...prev };
              if (state === "neutral") delete next[tag];
              else next[tag] = state;
              return next;
            })
          }
          onDiscoveryChange={handleDiscoveryChange}
          onLimitChange={setLimit}
          onExcludeRefArtistsChange={setExcludeRefArtists}
          onExcludeExplicitChange={setExcludeExplicit}
          onUseFeedbackChange={setUseFeedback}
          onResetToReference={() => initializeEditorFromAnalysis(analysis)}
          onBack={() => setPage("home")}
          onGenerate={handleGenerateRecommendations}
        />
      )}

      {page === "results" && recommendationResult && (
        <RecommendationsPage
          result={recommendationResult}
          feedbackState={feedbackState}
          hiddenInView={hiddenInView}
          isGenerating={isGenerating}
          onFeedback={handleFeedback}
          onRegenerate={handleGenerateRecommendations}
          onEditPreferences={() => setPage("editor")}
        />
      )}

      {page === "saved" && (
        <SavedPage
          savedTracks={savedTracks}
          isLoading={isLoadingSaved}
          onRemoveSaved={handleRemoveSaved}
        />
      )}
    </div>
  );
}
