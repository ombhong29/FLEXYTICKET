
const showId = window.FLEXI_SHOW_ID;


const requestedSeats = Math.max(
    1,
    Math.min(Number(window.FLEXI_MAX_SEATS) || 10, 10)
);

console.log("FlexiTicket Show ID:", showId);
console.log("Current page:", window.location.pathname);

const selectedSeats = new Map();
const seatsById = new Map();
const buttonsById = new Map();

const layout = document.getElementById("layout");
const selectedContainer = document.getElementById("selected-seats");
const totalElement = document.getElementById("total");
const continueButton = document.getElementById("continue-btn");
const notice = document.getElementById("notice");
const liveBadge = document.getElementById("live");


/* ==========================================
   SEAT BOOKING SUMMARY
========================================== */

function updateSummary() {
    if (!selectedContainer || !totalElement || !continueButton) return;

    const seats = [...selectedSeats.values()];

    const total = seats.reduce(
        (sum, seat) => sum + Number(seat.price),
        0
    );

    selectedContainer.innerHTML = "";

    if (seats.length === 0) {
        selectedContainer.innerHTML =
            '<p class="text-secondary">No seats selected.</p>';
    } else {
        seats.forEach(seat => {
            const item = document.createElement("div");
            item.className = "selected-seat-item";

            const name = document.createElement("span");
            name.textContent = `${seat.row}${seat.number}`;

            const price = document.createElement("span");
            price.textContent = `₹${Number(seat.price).toFixed(2)}`;

            item.append(name, price);
            selectedContainer.appendChild(item);
        });
    }

    totalElement.textContent = `₹${total.toFixed(2)}`;
    continueButton.disabled = seats.length !== requestedSeats;
}


/* ==========================================
   SEAT STATUS
========================================== */

function paintSeat(seat) {
    const button = buttonsById.get(seat.id);

    if (!button) return;

    const available = seat.status === "AVAILABLE";
    const selected = selectedSeats.has(seat.id);

    button.className = "seat-button";

    if (!available) {
        button.classList.add("unavailable");
        button.disabled = true;
    } else if (selected) {
        button.classList.add("selected");
        button.disabled = false;
    } else {
        button.classList.add("available");
        button.disabled = false;
    }
}


function toggleSeat(seat) {
    if (seat.status !== "AVAILABLE") return;

    if (selectedSeats.has(seat.id)) {
        selectedSeats.delete(seat.id);
    } else {
        if (selectedSeats.size >= requestedSeats) {
            if (notice) {
                notice.textContent =
                    `You can select a maximum of ${requestedSeats} seats.`;
            }
            return;
        }       

        selectedSeats.set(seat.id, seat);
    }

    if (notice) notice.textContent = "";

    paintSeat(seat);
    updateSummary();
}




/* RENDER SEATS */

/* ==========================================
   RENDER SEATS
========================================== */

function renderSeats(seats) {
    if (!layout) return;

    layout.innerHTML = "";
    buttonsById.clear();
    seatsById.clear();

    // Preserve selections that are still available.
    for (const [id] of selectedSeats) {
        const updatedSeat = seats.find(
            seat => seat.id === id && seat.status === "AVAILABLE"
        );

        if (!updatedSeat) {
            selectedSeats.delete(id);
        } else {
            selectedSeats.set(id, updatedSeat);
        }
    }

    const categoryStrip = document.getElementById("categoryStrip");

    if (categoryStrip) {
        categoryStrip.innerHTML = "";
    }

    if (!seats.length) {
        layout.textContent = "No seats available.";
        updateSummary();
        return;
    }

    // Group seats by category.
    const categories = new Map();

    seats.forEach(seat => {
        seatsById.set(seat.id, seat);

        if (!categories.has(seat.category)) {
            categories.set(seat.category, []);
        }

        categories.get(seat.category).push(seat);
    });

    // Desired seating order.
    const categoryOrder = [
        "Recliner",
        "Prime Plus",
        "Prime",
        "Classic",
        "Regular",
        "Premium"
    ];

    const orderedCategories = [...categories.entries()].sort(
        (a, b) => {
            const indexA = categoryOrder.indexOf(a[0]);
            const indexB = categoryOrder.indexOf(b[0]);

            return (indexA === -1 ? 999 : indexA) -
                   (indexB === -1 ? 999 : indexB);
        }
    );

    // Render each category.
    orderedCategories.forEach(([categoryName, categorySeats]) => {

        // CATEGORY PRICE CARD
        if (categoryStrip) {
            const card = document.createElement("div");
            card.className = "ft-category";

            const dot = document.createElement("span");
            dot.className = "ft-category-dot";

            const details = document.createElement("div");

            const name = document.createElement("strong");
            name.textContent = categoryName.toUpperCase();

            const description = document.createElement("small");
            description.textContent = "Seat category";

            const price = document.createElement("b");
            price.textContent =
                `₹${Number(categorySeats[0].price).toFixed(2)}`;

            details.append(name, description);
            card.append(dot, details, price);

            categoryStrip.appendChild(card);
        }

        // CATEGORY SEAT SECTION
        const categorySection = document.createElement("div");
        categorySection.className = "ft-seat-category";

        const heading = document.createElement("h4");
        heading.className = "ft-seat-category-title";
        heading.textContent = categoryName;

        categorySection.appendChild(heading);

        // Group seats by row inside this category.
        const rows = new Map();

        categorySeats.forEach(seat => {
            if (!rows.has(seat.row)) {
                rows.set(seat.row, []);
            }

            rows.get(seat.row).push(seat);
        });

        // Render each row.
        rows.forEach((rowSeats, rowName) => {

            rowSeats.sort((a, b) => a.number - b.number);

            const row = document.createElement("div");
            row.className = "seat-row";

            const label = document.createElement("span");
            label.className = "row-label";
            label.textContent = rowName;

            row.appendChild(label);

            rowSeats.forEach(seat => {

                const button = document.createElement("button");

                button.type = "button";
                button.className = "seat-button";
                button.textContent = seat.number;

                button.title =
                    `${seat.row}${seat.number} | ${seat.category} | ₹${seat.price}`;

                button.setAttribute(
                    "aria-label",
                    `${seat.category} seat ${seat.row}${seat.number}`
                );

                button.addEventListener("click", () => {
                    toggleSeat(seat);
                });

                row.appendChild(button);

                buttonsById.set(seat.id, button);

                paintSeat(seat);
            });

            categorySection.appendChild(row);
        });

        layout.appendChild(categorySection);
    });

    updateSummary();
}

function restoreSavedMovieSeats() {

    if (!window.FLEXI_IS_AUTHENTICATED) return;

    const storageKey = `flexi_movie_selection_${showId}`;

    const savedData = sessionStorage.getItem(storageKey);

    if (!savedData) return;

    try {

        const savedIds = JSON.parse(savedData);

        if (!Array.isArray(savedIds)) {
            throw new Error("Invalid saved seat selection.");
        }

        selectedSeats.clear();

        let unavailableCount = 0;

        savedIds.slice(0, requestedSeats).forEach(id => {

            const seat = seatsById.get(Number(id));

            if (
            seat &&
            (
                seat.status === "AVAILABLE" ||
                seat.held_by_current_session === true
            )
            ) {

                selectedSeats.set(seat.id, seat);

                paintSeat(seat);

            } else {

                unavailableCount++;

            }
        });

        if (unavailableCount > 0 && notice) {
            notice.textContent =
                `${unavailableCount} previously selected seat(s) are no longer available. Please review your selection.`;
        }

        updateSummary();

    } catch (error) {

        console.error("Unable to restore movie seats:", error);

    } finally {

        sessionStorage.removeItem(storageKey);

    }
}

/* ==========================================
   LOAD SEATS
========================================== */

async function loadSeats() {
    if (!showId || !layout) return;

    try {
        const response = await fetch(
            `/api/shows/${showId}/seats/`
        );

        if (!response.ok) {
            throw new Error("Unable to load seats.");
        }

        const seats = await response.json();

        renderSeats(seats);
        
        restoreSavedMovieSeats();
    } catch (error) {
        console.error(error);
        layout.textContent = "Unable to load seats. Please refresh.";
    }
}


/* ==========================================
   WEBSOCKET LIVE UPDATES
========================================== */

function applyLiveUpdates(changes) {
    for (const change of changes) {
        const seat = seatsById.get(change.id);

        if (!seat) continue;

        seat.status = change.status;

        if (
            change.status !== "AVAILABLE" &&
            selectedSeats.has(seat.id)
        ) {
            selectedSeats.delete(seat.id);

            if (notice) {
                notice.textContent =
                    `Seat ${seat.row}${seat.number} is no longer available.`;
            }
        }

        paintSeat(seat);
    }

    updateSummary();
}


function connectWebSocket() {
    if (!showId || !liveBadge) return;

    const protocol =
        window.location.protocol === "https:" ? "wss" : "ws";

    const socket = new WebSocket(
        `${protocol}://${window.location.host}/ws/shows/${showId}/seats/`
    );

    socket.onopen = () => {
        liveBadge.textContent = "Live";
        liveBadge.className = "badge text-bg-success";

        loadSeats();
    };

    socket.onmessage = event => {
        try {
            const message = JSON.parse(event.data);

            if (message.type === "seats") {
                applyLiveUpdates(message.seats);
            }
        } catch (error) {
            console.error("Invalid WebSocket message:", error);
        }
    };

    socket.onclose = () => {
        liveBadge.textContent = "Reconnecting...";
        liveBadge.className = "badge text-bg-warning";

        setTimeout(connectWebSocket, 3000);
    };

    socket.onerror = error => {
        console.error("WebSocket error:", error);
        socket.close();
    };
}


/* ==========================================
   INITIALIZE SEAT BOOKING
========================================== */

if (
    window.FLEXI_SHOW_ID &&
    layout &&
    selectedContainer
) {
    connectWebSocket();
}


/* ==========================================
   CREATE BOOKING
========================================== */

async function createBooking() {

    const seats = [...selectedSeats.values()];

    if (!window.FLEXI_IS_AUTHENTICATED) {

        if (seats.length !== requestedSeats) {
            if (notice) {
                notice.textContent =
                    `Please select exactly ${requestedSeats} seats to continue.`;
            }
            return;
        }

        const csrfInput = document.querySelector(
            '#csrf-form [name="csrfmiddlewaretoken"]'
        );

        if (!csrfInput) {
            if (notice) {
                notice.textContent =
                    "Security token missing. Please refresh the page.";
            }
            return;
        }

        const seatIds = seats.map(seat => seat.id);

        continueButton.disabled = true;
        continueButton.textContent = "Holding seats...";

        if (notice) notice.textContent = "";

        try {
            // Ask the backend to create the actual Redis seat hold.
            const response = await fetch("/api/bookings/guest-hold/", {
                method: "POST",
                credentials: "same-origin",

                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfInput.value
                },

                body: JSON.stringify({
                    show_id: showId,
                    seat_ids: seatIds
                })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Unable to hold your selected seats."
                );
            }

            // Save the selection only after the server confirms the hold.
            const storageKey = `flexi_movie_selection_${showId}`;

            sessionStorage.setItem(
                storageKey,
                JSON.stringify(seatIds)
            );

            // Preserve the original page and query parameters.
            const next = encodeURIComponent(
                window.location.pathname + window.location.search
            );

            window.location.href =
                `${window.FLEXI_LOGIN_URL}?next=${next}`;

        } catch (error) {
            console.error("Guest seat hold error:", error);

            if (notice) {
                notice.textContent = error.message;
            }

            await loadSeats();

        } finally {
            if (continueButton) {
                continueButton.disabled = false;
                continueButton.textContent = "Continue";
            }
        }

        return;
    }

    if (seats.length !== requestedSeats) {
        if (notice) {
            notice.textContent =
                `Please select exactly ${requestedSeats} seats to continue.`;
        }
        return;
    }

    const csrfInput = document.querySelector(
        '#csrf-form [name="csrfmiddlewaretoken"]'
    );

    if (!csrfInput) {
        if (notice) {
            notice.textContent =
                "Security token missing. Please refresh the page.";
        }
        return;
    }

    const csrfToken = csrfInput.value;

    continueButton.disabled = true;
    continueButton.textContent = "Creating booking...";

    if (notice) notice.textContent = "";

    try {
        const response = await fetch("/api/bookings/", {
            method: "POST",
            credentials: "same-origin",

            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken
            },

            body: JSON.stringify({
                show: showId,
                seat_ids: seats.map(seat => seat.id)
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.detail || JSON.stringify(data)
            );
        }

        if (notice) {
            notice.textContent = "Booking created successfully!";
        }

        window.location.href = `/checkout/${data.id}/`;

    } catch (error) {
        console.error("Booking error:", error);

        if (notice) notice.textContent = error.message;

        await loadSeats();

    } finally {
        if (continueButton) {
            continueButton.textContent = "Continue";
            updateSummary();
        }
    }
}


continueButton?.addEventListener("click", createBooking);


/* ==========================================
   FLEXITICKET POSTER CAROUSELS
========================================== */

document.addEventListener("DOMContentLoaded", function () {

    function initializePosterCarousel(carouselId) {

        const carousel = document.getElementById(carouselId);

        if (!carousel) return;

        const posters = Array.from(
            carousel.querySelectorAll(".poster-item")
        );

        const previousButton = carousel.querySelector(
            `[data-carousel-prev="${carouselId}"]`
        );

        const nextButton = carousel.querySelector(
            `[data-carousel-next="${carouselId}"]`
        );

        if (!posters.length || !previousButton || !nextButton) {
            return;
        }

        const postersPerPage = 4;
        let currentPage = 0;

        const totalPages = Math.ceil(
            posters.length / postersPerPage
        );

        function updateCarousel() {

            const start = currentPage * postersPerPage;
            const end = start + postersPerPage;

            posters.forEach((poster, index) => {
                poster.classList.toggle(
                    "is-hidden",
                    index < start || index >= end
                );
            });

            previousButton.disabled = currentPage === 0;
            nextButton.disabled = currentPage >= totalPages - 1;
        }

        previousButton.addEventListener("click", function () {
            if (currentPage > 0) {
                currentPage--;
                updateCarousel();
            }
        });

        nextButton.addEventListener("click", function () {
            if (currentPage < totalPages - 1) {
                currentPage++;
                updateCarousel();
            }
        });

        updateCarousel();
    }

    initializePosterCarousel("eventsCarousel");
    initializePosterCarousel("showsCarousel");
    initializePosterCarousel("moviesCarousel");
    initializePosterCarousel("eventsRecommendationCarousel");


    /* ==========================================
       EVENT DESCRIPTION READ MORE
    ========================================== */

    function checkEventDescriptions() {

        const descriptions = document.querySelectorAll(
            "#eventsCarousel .event-description"
        );

        descriptions.forEach(description => {

            const readMore = description
                .nextElementSibling
                ?.querySelector(".read-more-link");

            if (!readMore) return;

            const isTruncated =
                description.scrollWidth > description.clientWidth;

            readMore.style.display = isTruncated
                ? "inline"
                : "none";
        });
    }

    checkEventDescriptions();

    window.addEventListener(
        "resize",
        checkEventDescriptions
    );

});


/* ==========================================
   SEARCHABLE CITY COMBOBOX
========================================== */

document.addEventListener("DOMContentLoaded", function () {

    const combobox = document.getElementById("cityCombobox");
    const cityForm = document.getElementById("cityForm");
    const cityInput = document.getElementById("cityInput");

    if (cityForm && cityInput) {

        if (cityInput.value.trim() !== "") {
            cityForm.classList.add("city-selected");
        }

        cityForm.addEventListener("submit", function () {
            cityForm.classList.add("city-selected");
        });
    }

    if (!combobox) return;

    const input = document.getElementById("cityInput");
    const dropdownBtn = document.getElementById("cityDropdownBtn");
    const dropdown = document.getElementById("cityDropdown");

    if (!input || !dropdownBtn || !dropdown) return;

    const options = Array.from(
        dropdown.querySelectorAll(".city-option")
    );

    const noResult = dropdown.querySelector(".city-no-result");

    function openDropdown() {
        dropdown.classList.add("show");
        input.setAttribute("aria-expanded", "true");
        filterCities();
    }

    function closeDropdown() {
        dropdown.classList.remove("show");
        input.setAttribute("aria-expanded", "false");

        options.forEach(option => {
            option.classList.remove("active");
        });
    }

    function filterCities() {

        const searchText = input.value.trim().toLowerCase();
        let visibleCount = 0;

        options.forEach(option => {

            const matches = option.textContent
                .toLowerCase()
                .includes(searchText);

            option.style.display = matches ? "block" : "none";

            if (matches) visibleCount++;
        });

        if (noResult) {
            noResult.style.display =
                visibleCount === 0 ? "block" : "none";
        }
    }

    dropdownBtn.addEventListener("click", function () {

        if (dropdown.classList.contains("show")) {
            closeDropdown();
        } else {
            openDropdown();
            input.focus();
        }
    });

    input.addEventListener("focus", openDropdown);

    input.addEventListener("input", function () {
        openDropdown();
        filterCities();
    });

    options.forEach(option => {

        option.addEventListener("click", function () {

            input.value = this.textContent.trim();
            closeDropdown();
        });
    });

    document.addEventListener("click", function (event) {

        if (!combobox.contains(event.target)) {
            closeDropdown();
        }
    });

    input.addEventListener("keydown", function (event) {

        const visibleOptions = options.filter(
            option => option.style.display !== "none"
        );

        if (event.key === "Escape") {
            closeDropdown();
        }

        if (event.key === "ArrowDown") {

            event.preventDefault();
            openDropdown();

            const updatedVisibleOptions = options.filter(
                option => option.style.display !== "none"
            );

            const current = updatedVisibleOptions.findIndex(
                option => option.classList.contains("active")
            );

            const next = Math.min(
                current + 1,
                updatedVisibleOptions.length - 1
            );

            updatedVisibleOptions.forEach(option => {
                option.classList.remove("active");
            });

            if (updatedVisibleOptions[next]) {
                updatedVisibleOptions[next].classList.add("active");

                updatedVisibleOptions[next].scrollIntoView({
                    block: "nearest"
                });
            }
        }

        if (
            event.key === "Enter" &&
            dropdown.classList.contains("show")
        ) {

            const active = visibleOptions.find(
                option => option.classList.contains("active")
            );

            if (active) {
                event.preventDefault();
                input.value = active.textContent.trim();
                closeDropdown();
            }
        }
    });

});


// ==========================================
// AUTOMATIC DEVICE LOCATION DETECTION
// ==========================================

document.addEventListener("DOMContentLoaded", function () {

    const detectBtn = document.getElementById("detectLocationBtn");
    const locationStatus = document.getElementById("locationStatus");
    const cityInput = document.getElementById("cityInput");
    const cityForm = document.getElementById("cityForm");

    if (!detectBtn || !locationStatus || !cityInput || !cityForm) {
        return;
    }
    // Restore previously detected city after page refresh
    try {
        const savedLocation = localStorage.getItem("flexiticket_location");

        if (savedLocation) {
            const locationData = JSON.parse(savedLocation);

            if (locationData.city) {
                cityInput.value = locationData.city;
                cityForm.classList.add("city-selected");

                locationStatus.textContent = "";
            }
        }
    } catch (error) {
        console.error("Could not restore saved location:", error);
    }

    detectBtn.addEventListener("click", function () {

        if (!navigator.geolocation) {
            locationStatus.textContent =
                "Your browser does not support location detection.";
            return;
        }

        detectBtn.disabled = true;
        locationStatus.textContent = "Detecting your location...";

        navigator.geolocation.getCurrentPosition(

            async function (position) {

                const latitude = position.coords.latitude;
                const longitude = position.coords.longitude;

                try {
                    const response = await fetch("/geolocation/detect-city/", {
                        method: "POST",
                        credentials: "same-origin",
                        headers: {
                            "Content-Type": "application/json",
                            "X-CSRFToken": getCookie("csrftoken")
                        },
                        body: JSON.stringify({
                            latitude: latitude,
                            longitude: longitude
                        })
                    });

                    const data = await response.json();

                    if (!response.ok || !data.success) {
                        throw new Error(
                            data.message || "Could not detect a supported city."
                        );
                    }

                    cityInput.value = data.city;
                    cityForm.classList.add("city-selected");

                    // Store detected location in browser localStorage
                    // Get locality using reverse geocoding
                    let locality = "";

                    try {
                        const localityResponse = await fetch(
                            "/geolocation/reverse-geocode/",
                            {
                                method: "POST",
                                credentials: "same-origin",
                                headers: {
                                    "Content-Type": "application/json",
                                    "X-CSRFToken": getCookie("csrftoken")
                                },
                                body: JSON.stringify({
                                    latitude: latitude,
                                    longitude: longitude
                                })
                            }
                        );

                        const localityData = await localityResponse.json();

                        if (localityResponse.ok && localityData.success) {
                            locality = localityData.locality || "";
                        }

                    } catch (error) {
                        console.error("Locality detection failed:", error);
                    }

                    // Save complete location information
                    const locationData = {
                        city: data.city,
                        locality: locality,
                        latitude: latitude,
                        longitude: longitude,
                        detectedAt: new Date().toISOString()
                    };

                    localStorage.setItem(
                        "flexiticket_location",
                        JSON.stringify(locationData)
                    );

                    locationStatus.textContent = locality
                        ? "Detected: " + data.city + " · " + locality
                        : "Detected city: " + data.city;

                    localStorage.setItem(
                        "flexiticket_location",
                        JSON.stringify(locationData)
                    );

                    locationStatus.textContent =
                        "Detected city: " + data.city;

                } catch (error) {
                    locationStatus.textContent =
                        error.message || "Location detection failed.";
                } finally {
                    detectBtn.disabled = false;
                }
            },

            function (error) {

                const messages = {
                    1: "Location permission was denied. Please allow access.",
                    2: "Your device could not determine your location.",
                    3: "Location request timed out. Please try again."
                };

                locationStatus.textContent =
                    messages[error.code] || "Unable to detect your location.";

                detectBtn.disabled = false;
            },

            {
                enableHighAccuracy: true,
                timeout: 15000,
                maximumAge: 60000
            }
        );
    });

});

// Read Django's CSRF cookie
function getCookie(name) {
    const cookies = document.cookie ? document.cookie.split(";") : [];

    for (let cookie of cookies) {
        cookie = cookie.trim();

        if (cookie.startsWith(name + "=")) {
            return decodeURIComponent(cookie.substring(name.length + 1));
        }
    }

    return "";
}


/* ==========================================
   FLEXITICKET THEME SWITCHER
========================================== */

document.addEventListener("DOMContentLoaded", function () {

    const themeSwitch = document.getElementById("themeModeSwitch");
    const themeLabel = document.getElementById("themeModeLabel");

    if (!themeSwitch || !themeLabel) return;

    function applyTheme(theme) {

        document.documentElement.setAttribute("data-theme", theme);

        themeSwitch.checked = theme === "dark";

        themeLabel.textContent =
            theme === "dark" ? "Dark Mode" : "Light Mode";

        localStorage.setItem("flexiticket_theme", theme);
    }

    const savedTheme = localStorage.getItem("flexiticket_theme") || "light";

    applyTheme(savedTheme);

    themeSwitch.addEventListener("change", function () {
        applyTheme(themeSwitch.checked ? "dark" : "light");
    });

});


/* ==========================================
   FLEXITICKET PROFILE DROPDOWN
========================================== */

document.addEventListener("DOMContentLoaded", function () {

    const profileButton = document.getElementById("profileDropdownBtn");
    const profileDropdown = document.getElementById("profileDropdown");

    if (!profileButton || !profileDropdown) return;

    profileButton.addEventListener("click", function (event) {

        event.stopPropagation();

        const isOpen = profileDropdown.classList.toggle("show");

        profileButton.setAttribute("aria-expanded", String(isOpen));
    });

    document.addEventListener("click", function (event) {

        if (
            !profileDropdown.contains(event.target) &&
            !profileButton.contains(event.target)
        ) {
            profileDropdown.classList.remove("show");
            profileButton.setAttribute("aria-expanded", "false");
        }
    });

    document.addEventListener("keydown", function (event) {

        if (event.key === "Escape") {

            profileDropdown.classList.remove("show");
            profileButton.setAttribute("aria-expanded", "false");

            profileButton.focus();
        }
    });

});