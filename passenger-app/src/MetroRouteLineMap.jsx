import React from "react";
import { formatStopName } from "./i18n.js";

export default function MetroRouteLineMap({
  activeLine,
  onChangeLine,
  greenStations,
  purpleStations,
  boardStation,
  exitStation,
  activeRouteStations = [],
  tapStep,
  pendingFrom,
  onStationTap,
  embedded = false,
  lang = "en",
  t,
}) {
  const isPurple = activeLine === "Purple";
  const stations = isPurple ? purpleStations : greenStations;
  const lineHex = isPurple ? "#7C3AED" : "#16A34A";

  const activeSet = new Set(activeRouteStations || []);
  const activePairs = new Set();
  for (let i = 0; i < (activeRouteStations || []).length - 1; i++) {
    const a = activeRouteStations[i];
    const b = activeRouteStations[i + 1];
    activePairs.add(`${a}|${b}`);
    activePairs.add(`${b}|${a}`);
  }

  return (
    <div className={embedded ? "metro-map-card embedded" : "metro-map-card"}>
      <div className="metro-line-tabs" role="tablist" aria-label={t("metroRouteMap")}>
        <button
          type="button"
          role="tab"
          aria-selected={activeLine === "Green"}
          className={`metro-line-tab green ${activeLine === "Green" ? "active" : ""}`}
          onClick={() => onChangeLine("Green")}
        >
          <span className="metro-tab-dot green" />
          <span>{t("greenLine")}</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeLine === "Purple"}
          className={`metro-line-tab purple ${activeLine === "Purple" ? "active" : ""}`}
          onClick={() => onChangeLine("Purple")}
        >
          <span className="metro-tab-dot purple" />
          <span>{t("purpleLine")}</span>
        </button>
      </div>

      <div className="metro-tap-hint">
        {tapStep === "to"
          ? `${t("tapForTo")} (${formatStopName(pendingFrom, lang)} → ?)`
          : t("tapForFrom")}
      </div>

      <div
        className={`metro-vertical-track ${isPurple ? "purple" : "green"}`}
        style={{ "--line-color": lineHex }}
      >
        {stations.map((st, idx) => {
          const prevSt = idx > 0 ? stations[idx - 1] : null;
          const nextSt = idx < stations.length - 1 ? stations[idx + 1] : null;
          const topSegActive = Boolean(prevSt && activePairs.has(`${prevSt.name}|${st.name}`));
          const bottomSegActive = Boolean(nextSt && activePairs.has(`${st.name}|${nextSt.name}`));
          const isFrom = st.name === (tapStep === "to" ? pendingFrom : boardStation);
          const isTo = tapStep === "from" && st.name === exitStation;
          const isInSegment = activeSet.has(st.name) || isFrom || isTo;
          const primaryName =
            lang === "kn" ? st.name_kn || formatStopName(st.name, "kn") : st.name_en || st.name;
          const secondaryName =
            lang === "kn" ? st.name_en || st.name : st.name_kn || formatStopName(st.name, "kn");

          return (
            <button
              type="button"
              key={`${activeLine}-${st.name}`}
              className={`metro-track-row ${isFrom || isTo ? "endpoint" : ""} ${
                isInSegment ? "in-segment" : ""
              }`}
              onClick={() => onStationTap(st.name)}
            >
              <span className="metro-track-rail" aria-hidden="true">
                <span
                  className={`metro-rail-seg top ${idx === 0 ? "hidden" : ""} ${
                    topSegActive ? "active" : ""
                  }`}
                />
                <span
                  className={`metro-track-node ${st.interchange ? "interchange" : ""} ${
                    isFrom || isTo ? "endpoint" : ""
                  } ${isInSegment ? "active" : ""}`}
                />
                <span
                  className={`metro-rail-seg bottom ${
                    idx === stations.length - 1 ? "hidden" : ""
                  } ${bottomSegActive ? "active" : ""}`}
                />
              </span>

              <span className="metro-track-info">
                <span className="metro-track-names">
                  <span className="metro-track-primary">{primaryName}</span>
                  {secondaryName && secondaryName !== primaryName && (
                    <span className="metro-track-secondary">{secondaryName}</span>
                  )}
                </span>

                <span className="metro-track-tags">
                  {isFrom && <span className="metro-node-tag from">{t("tagBoard")}</span>}
                  {isTo && <span className="metro-node-tag to">{t("tagGetOff")}</span>}
                  {st.interchange && (
                    <span className="metro-node-tag interchange">{t("interchangeTag")}</span>
                  )}
                </span>
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
