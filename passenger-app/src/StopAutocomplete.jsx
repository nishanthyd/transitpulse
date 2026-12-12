import React, { useEffect, useMemo, useRef, useState } from "react";
import { Search, X } from "lucide-react";
import { filterBilingualPlaces } from "./transitFallbackData.js";

export default function StopAutocomplete({
  items,
  allItems = null,
  valueId,
  excludeId = null,
  onSelect,
  lang = "en",
  placeholder = "",
  ariaLabel = "",
  emptyHint = "",
  noResultsText = "No matches found",
  clearLabel = "Clear",
  waitingWord = "waiting",
  mode = "bus",
  t,
}) {
  const selectedItem = useMemo(
    () => (allItems || items || []).find((it) => it.id === valueId) || null,
    [allItems, items, valueId]
  );

  const displayLabel = useMemo(() => {
    if (!selectedItem) return "";
    return lang === "kn"
      ? selectedItem.name_kn || selectedItem.name_en || selectedItem.name
      : selectedItem.name_en || selectedItem.name;
  }, [selectedItem, lang]);

  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState(displayLabel);
  const [hasTyped, setHasTyped] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);

  const rootRef = useRef(null);
  const inputRef = useRef(null);
  const listRef = useRef(null);

  // Sync input label when selected value or UI language changes while closed
  useEffect(() => {
    if (!isOpen) {
      setQuery(displayLabel);
      setHasTyped(false);
    }
  }, [displayLabel, isOpen]);

  // Outside-click / tap dismissal
  useEffect(() => {
    const handleOutside = (e) => {
      if (rootRef.current && !rootRef.current.contains(e.target)) {
        setIsOpen(false);
        setHasTyped(false);
        setQuery(displayLabel);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("touchstart", handleOutside);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("touchstart", handleOutside);
    };
  }, [displayLabel]);

  const searchString = hasTyped ? query : "";
  const matches = useMemo(
    () =>
      filterBilingualPlaces(items, searchString, {
        excludeId,
        maxOnEmpty: mode === "metro" ? 18 : 16,
      }),
    [items, searchString, excludeId, mode]
  );

  useEffect(() => {
    setActiveIndex(0);
  }, [searchString, isOpen]);

  useEffect(() => {
    if (!isOpen || !listRef.current) return;
    const activeEl = listRef.current.querySelector(`[data-idx="${activeIndex}"]`);
    if (activeEl && typeof activeEl.scrollIntoView === "function") {
      activeEl.scrollIntoView({ block: "nearest" });
    }
  }, [activeIndex, isOpen]);

  const commitSelect = (item) => {
    if (!item) return;
    onSelect(item.id, item);
    const nextLabel =
      lang === "kn" ? item.name_kn || item.name_en : item.name_en || item.name;
    setQuery(nextLabel);
    setHasTyped(false);
    setIsOpen(false);
    inputRef.current?.blur();
  };

  const handleFocus = () => {
    setIsOpen(true);
    setHasTyped(false);
    setQuery("");
  };

  const handleClear = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setQuery("");
    setHasTyped(true);
    setIsOpen(true);
    inputRef.current?.focus();
  };

  const handleKeyDown = (e) => {
    if (!isOpen && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
      setIsOpen(true);
      return;
    }
    if (!isOpen) return;

    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((idx) => (matches.length ? (idx + 1) % matches.length : 0));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((idx) =>
        matches.length ? (idx - 1 + matches.length) % matches.length : 0
      );
    } else if (e.key === "Enter") {
      if (matches.length > 0) {
        e.preventDefault();
        commitSelect(matches[activeIndex] || matches[0]);
      }
    } else if (e.key === "Escape") {
      e.preventDefault();
      setIsOpen(false);
      setHasTyped(false);
      setQuery(displayLabel);
      inputRef.current?.blur();
    }
  };

  return (
    <div className="autocomplete-wrap" ref={rootRef}>
      <div className={`autocomplete-input-box ${isOpen ? "focused" : ""}`}>
        <Search size={15} className="autocomplete-search-icon" aria-hidden="true" />
        <input
          ref={inputRef}
          type="text"
          className="autocomplete-input"
          value={query}
          placeholder={placeholder || displayLabel}
          aria-label={ariaLabel}
          aria-expanded={isOpen}
          aria-autocomplete="list"
          role="combobox"
          autoComplete="off"
          onFocus={handleFocus}
          onChange={(e) => {
            setQuery(e.target.value);
            setHasTyped(true);
            if (!isOpen) setIsOpen(true);
          }}
          onKeyDown={handleKeyDown}
        />
        {(query || isOpen) && (
          <button
            type="button"
            className="autocomplete-clear-btn"
            onMouseDown={(e) => e.preventDefault()}
            onClick={handleClear}
            aria-label={clearLabel}
            title={clearLabel}
          >
            <X size={14} />
          </button>
        )}
      </div>

      {isOpen && (
        <div className="autocomplete-menu" ref={listRef} role="listbox">
          {!hasTyped && emptyHint && (
            <div className="autocomplete-hint-row">{emptyHint}</div>
          )}
          {matches.length === 0 ? (
            <div className="autocomplete-empty-row">{noResultsText}</div>
          ) : (
            matches.map((item, idx) => {
              const primary = lang === "kn" ? item.name_kn : item.name_en;
              const secondary = lang === "kn" ? item.name_en : item.name_kn;
              const isSel = item.id === valueId;
              const isAct = idx === activeIndex;

              return (
                <button
                  type="button"
                  key={item.id}
                  data-idx={idx}
                  role="option"
                  aria-selected={isSel}
                  className={`autocomplete-option ${isAct ? "active" : ""} ${
                    isSel ? "selected" : ""
                  }`}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    commitSelect(item);
                  }}
                >
                  <div className="autocomplete-opt-main">
                    <span className="autocomplete-opt-primary">{primary}</span>
                    {secondary && secondary !== primary && (
                      <span className="autocomplete-opt-secondary">{secondary}</span>
                    )}
                  </div>

                  <div className="autocomplete-opt-badges">
                    {mode === "metro" && Array.isArray(item.lines) ? (
                      item.lines.map((ln) => {
                        const low = ln.toLowerCase();
                        const dotCls = low.includes("purple")
                          ? "purple"
                          : low.includes("yellow")
                          ? "yellow"
                          : low.includes("pink")
                          ? "pink"
                          : "green";
                        const lineText = t ? t(`${dotCls}Short`) : ln.replace(" Line", "");
                        return (
                          <span key={ln} className="autocomplete-line-badge">
                            <span className={`metro-dot ${dotCls}`} />
                            <span>{lineText}</span>
                          </span>
                        );
                      })
                    ) : (
                      <>
                        {Array.isArray(item.routes) && item.routes.length > 0 && (
                          <span className="autocomplete-route-tag">
                            {item.routes.slice(0, 2).join(" • ")}
                          </span>
                        )}
                        {Number(item.waiting_count || 0) > 0 && (
                          <span className="autocomplete-wait-tag">
                            {item.waiting_count} {waitingWord}
                          </span>
                        )}
                      </>
                    )}
                  </div>
                </button>
              );
            })
          )}
        </div>
      )}
    </div>
  );
}
