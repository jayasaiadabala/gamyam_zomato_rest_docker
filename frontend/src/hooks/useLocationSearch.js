import { useEffect, useRef, useState } from "react";
import { resolveLocation, searchLocations } from "../api/locations";

export function useLocationSearch(onError) {
  const [locationQuery, setLocationQuery] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [showDropdown, setShowDropdown] = useState(false);
  const [searchingLocations, setSearchingLocations] = useState(false);
  const [resolvingLocation, setResolvingLocation] = useState(false);
  const [selectedLocation, setSelectedLocation] = useState(null);

  const searchContainerRef = useRef(null);

  useEffect(() => {
    const handleOutsideClick = (e) => {
      if (searchContainerRef.current && !searchContainerRef.current.contains(e.target)) {
        setShowDropdown(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  useEffect(() => {
    const q = locationQuery.trim();
    if (!q || (selectedLocation && q === selectedLocation.title)) {
      setSearchResults([]);
      setShowDropdown(false);
      return;
    }

    const timer = setTimeout(async () => {
      setSearchingLocations(true);
      try {
        const data = await searchLocations(q);
        setSearchResults(data.locations || []);
        setShowDropdown(true);
      } catch (err) {
        console.error("Location search error:", err);
      } finally {
        setSearchingLocations(false);
      }
    }, 300);

    return () => clearTimeout(timer);
  }, [locationQuery, selectedLocation]);

  const handleQueryChange = (value) => {
    setLocationQuery(value);
    if (selectedLocation && value !== selectedLocation.title) {
      setSelectedLocation(null);
    }
  };

  const handleFocus = () => {
    if (searchResults.length > 0 && !selectedLocation) {
      setShowDropdown(true);
    }
  };

  const lockLocation = async (loc) => {
    setLocationQuery(loc.title);
    setShowDropdown(false);
    setResolvingLocation(true);
    if (onError) onError(null);

    try {
      const data = await resolveLocation(loc);
      setSelectedLocation(data.location || loc);
    } catch {
      setSelectedLocation(loc);
    } finally {
      setResolvingLocation(false);
    }
  };

  return {
    searchContainerRef,
    locationQuery,
    searchResults,
    showDropdown,
    searchingLocations,
    resolvingLocation,
    selectedLocation,
    handleQueryChange,
    handleFocus,
    lockLocation,
  };
}
