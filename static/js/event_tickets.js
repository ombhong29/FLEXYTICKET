
/* ==========================================
   FLEXITICKET EVENT TICKET BOOKING
   Ground-event category selection
========================================== */

const eventShowId = window.FLEXI_EVENT_SHOW_ID;

const eventRequestedTickets = Math.max(
    1,
    Math.min(Number(window.FLEXI_EVENT_MAX_TICKETS) || 1, 10)
);

const eventSelectedTickets = new Map();
const eventSeatsById = new Map();

const eventLayout = document.getElementById("event-layout");
const eventSelectedContainer = document.getElementById("event-selected-tickets");
const eventTotalElement = document.getElementById("event-total");
const eventContinueButton = document.getElementById("event-continue-btn");
const eventNotice = document.getElementById("event-notice");
const eventLiveBadge = document.getElementById("event-live");

const eventCategoryOrder = [
    "FanPit Left",
    "FanPit Right",
    "VVIP",
    "VIP"
];


/* ==========================================
   CATEGORY HELPERS
========================================== */

function getCategorySeats(categoryName) {
    return [...eventSeatsById.values()].filter(
        seat => seat.category === categoryName
    );
}

function getSelectedCategorySeats(categoryName) {
    return [...eventSelectedTickets.values()].filter(
        seat => seat.category === categoryName
    );
}

function getSelectedCount() {
    return eventSelectedTickets.size;
}


/* ==========================================
   UPDATE BOOKING SUMMARY
========================================== */

function updateEventSummary() {

    const tickets = [...eventSelectedTickets.values()];

    eventSelectedContainer.innerHTML = "";

    let total = 0;

    if (tickets.length === 0) {
        eventSelectedContainer.innerHTML = `
            <p class="ft-ticket-summary-empty">
                No tickets selected yet.
            </p>
        `;
    }

    eventCategoryOrder.forEach(categoryName => {

        const categoryTickets = tickets.filter(
            ticket => ticket.category === categoryName
        );

        if (categoryTickets.length === 0) return;

        const price = Number(categoryTickets[0].price);
        const subtotal = price * categoryTickets.length;

        total += subtotal;

        const item = document.createElement("div");
        item.className = "ft-ticket-summary-item";

        const name = document.createElement("span");
        name.textContent =
            `${categoryName} × ${categoryTickets.length}`;

        const amount = document.createElement("strong");
        amount.textContent =
            `₹${subtotal.toLocaleString("en-IN", {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            })}`;

        item.append(name, amount);
        eventSelectedContainer.appendChild(item);
    });

    eventTotalElement.textContent =
        `₹${total.toLocaleString("en-IN", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        })}`;

    eventContinueButton.disabled =
        tickets.length !== eventRequestedTickets;
}


/* ==========================================
   ADD TICKET
========================================== */

function addEventTicket(categoryName) {

    const selectedCount = getSelectedCount();

    if (selectedCount >= eventRequestedTickets) {
        eventNotice.textContent =
            `You can select only ${eventRequestedTickets} tickets.`;
        return;
    }

    const selectedInCategory =
        getSelectedCategorySeats(categoryName).length;

    const availableSeat = getCategorySeats(categoryName).find(
        seat =>
            seat.status === "AVAILABLE" &&
            !eventSelectedTickets.has(seat.id)
    );

    if (!availableSeat) {
        eventNotice.textContent =
            `No more ${categoryName} tickets are available.`;
        return;
    }

    eventSelectedTickets.set(
        availableSeat.id,
        availableSeat
    );

    eventNotice.textContent = "";

    renderEventCategories();
    updateEventSummary();
}


/* ==========================================
   REMOVE TICKET
========================================== */

function removeEventTicket(categoryName) {

    const selectedSeats =
        getSelectedCategorySeats(categoryName);

    if (selectedSeats.length === 0) return;

    const lastSelectedSeat =
        selectedSeats[selectedSeats.length - 1];

    eventSelectedTickets.delete(lastSelectedSeat.id);

    eventNotice.textContent = "";

    renderEventCategories();
    updateEventSummary();
}


/* ==========================================
   RENDER CATEGORY CARDS
========================================== */

function renderEventCategories() {

    eventLayout.innerHTML = "";

    eventCategoryOrder.forEach(categoryName => {

        const categorySeats = getCategorySeats(categoryName);

        if (categorySeats.length === 0) return;

        const available = categorySeats.filter(
            seat => seat.status === "AVAILABLE"
        ).length;

        const selected =
            getSelectedCategorySeats(categoryName).length;

        const price = Number(categorySeats[0].price);

        const card = document.createElement("div");
        card.className = "ft-ticket-category-card";

        const details = document.createElement("div");
        details.className = "ft-ticket-category-details";

        const name = document.createElement("div");
        name.className = "ft-ticket-category-name";
        name.textContent = categoryName;

        const availability = document.createElement("div");
        availability.className = "ft-ticket-category-availability";

        availability.textContent =
            available > 0
                ? `${available} tickets available`
                : "Sold out";

        details.append(name, availability);

        const controls = document.createElement("div");
        controls.className = "ft-ticket-category-controls";

        const priceElement = document.createElement("div");
        priceElement.className = "ft-ticket-category-price";

        priceElement.textContent =
            `₹${price.toLocaleString("en-IN")}`;

        const quantityControl = document.createElement("div");
        quantityControl.className = "ft-ticket-quantity-control";

        const minusButton = document.createElement("button");
        minusButton.type = "button";
        minusButton.textContent = "−";
        minusButton.setAttribute(
            "aria-label",
            `Remove one ${categoryName} ticket`
        );
        minusButton.disabled = selected === 0;

        minusButton.addEventListener("click", () => {
            removeEventTicket(categoryName);
        });

        const quantity = document.createElement("span");
        quantity.className = "ft-ticket-quantity";
        quantity.textContent = selected;

        const plusButton = document.createElement("button");
        plusButton.type = "button";
        plusButton.textContent = "+";
        plusButton.setAttribute(
            "aria-label",
            `Add one ${categoryName} ticket`
        );

        plusButton.disabled =
            available === 0 ||
            getSelectedCount() >= eventRequestedTickets;

        plusButton.addEventListener("click", () => {
            addEventTicket(categoryName);
        });

        quantityControl.append(
            minusButton,
            quantity,
            plusButton
        );

        controls.append(priceElement, quantityControl);

        card.append(details, controls);

        eventLayout.appendChild(card);
    });

    if (eventLayout.children.length === 0) {
        eventLayout.textContent =
            "No event ticket categories are currently available.";
    }
}


/* ==========================================
   LOAD EVENT TICKETS
========================================== */

async function loadEventTickets() {

    if (!eventShowId || !eventLayout) return;

    try {

        const response = await fetch(
            `/api/shows/${eventShowId}/seats/`
        );

        if (!response.ok) {
            throw new Error("Unable to load event tickets.");
        }

        const seats = await response.json();

        eventSeatsById.clear();

        seats.forEach(seat => {
            eventSeatsById.set(seat.id, seat);
        });

        // Keep selected tickets only if still available.
        for (const [id] of eventSelectedTickets) {

            const updatedSeat = eventSeatsById.get(id);

            if (!updatedSeat || updatedSeat.status !== "AVAILABLE") {
                eventSelectedTickets.delete(id);
            } else {
                eventSelectedTickets.set(id, updatedSeat);
            }
        }

        renderEventCategories();
        updateEventSummary();
        restoreSavedEventTickets();

    } catch (error) {

        console.error(error);

        eventLayout.textContent =
            "Unable to load tickets. Please refresh the page.";
    }
}
function restoreSavedEventTickets() {

    if (!window.FLEXI_EVENT_IS_AUTHENTICATED) return;

    const storageKey = `flexi_event_selection_${eventShowId}`;

    const savedData = sessionStorage.getItem(storageKey);

    if (!savedData) return;

    try {

        const savedIds = JSON.parse(savedData);

        if (!Array.isArray(savedIds)) {
            throw new Error("Invalid saved event ticket selection.");
        }

        eventSelectedTickets.clear();

        let unavailableCount = 0;

        savedIds.slice(0, eventRequestedTickets).forEach(id => {

            const ticket = eventSeatsById.get(Number(id));

            if (
            ticket &&
            (
                ticket.status === "AVAILABLE" ||
                ticket.held_by_current_session === true
            )
            ){

                eventSelectedTickets.set(ticket.id, ticket);

            } else {

                unavailableCount++;

            }
        });

        // Refresh category cards and selected ticket summary.
        renderEventCategories();
        updateEventSummary();

        if (unavailableCount > 0 && eventNotice) {

            eventNotice.textContent =
                `${unavailableCount} previously selected ticket(s) are no longer available. Please review your selection.`;

        }

    } catch (error) {

        console.error("Unable to restore event tickets:", error);

    } finally {

        sessionStorage.removeItem(storageKey);

    }
}

/* ==========================================
   LIVE EVENT TICKET UPDATES
========================================== */

function applyEventLiveUpdates(changes) {

    let selectionChanged = false;

    changes.forEach(change => {

        const seat = eventSeatsById.get(change.id);

        if (!seat) return;

        seat.status = change.status;

        if (
            change.status !== "AVAILABLE" &&
            eventSelectedTickets.has(seat.id)
        ) {

            eventSelectedTickets.delete(seat.id);

            eventNotice.textContent =
                "One of your selected tickets is no longer available. Please select another ticket.";

            selectionChanged = true;
        }
    });

    renderEventCategories();
    updateEventSummary();
}


/* ==========================================
   CONNECT WEBSOCKET
========================================== */

function connectEventWebSocket() {

    if (!eventShowId || !eventLiveBadge) return;

    const protocol =
        window.location.protocol === "https:" ? "wss" : "ws";

    const socket = new WebSocket(
        `${protocol}://${window.location.host}/ws/shows/${eventShowId}/seats/`
    );

    socket.onopen = () => {

        eventLiveBadge.textContent = "Live";

        loadEventTickets();
    };

    socket.onmessage = event => {

        try {

            const message = JSON.parse(event.data);

            if (message.type === "seats") {
                applyEventLiveUpdates(message.seats);
            }

        } catch (error) {

            console.error(
                "Invalid event WebSocket message:",
                error
            );
        }
    };

    socket.onclose = () => {

        eventLiveBadge.textContent = "Reconnecting...";

        setTimeout(connectEventWebSocket, 3000);
    };

    socket.onerror = error => {

        console.error("Event WebSocket error:", error);

        socket.close();
    };
}


/* ==========================================
   CREATE EVENT BOOKING
========================================== */

async function createEventBooking() {

    const tickets = [...eventSelectedTickets.values()];

    if (!window.FLEXI_EVENT_IS_AUTHENTICATED) {

        if (tickets.length !== eventRequestedTickets) {
            eventNotice.textContent =
                `Please select exactly ${eventRequestedTickets} tickets.`;
            return;
        }

        const csrfInput = document.querySelector(
            '#event-csrf-form [name="csrfmiddlewaretoken"]'
        );

        if (!csrfInput) {
            eventNotice.textContent =
                "Security token missing. Please refresh the page.";
            return;
        }

        const seatIds = tickets.map(ticket => ticket.id);

        eventContinueButton.disabled = true;
        eventContinueButton.textContent = "Holding tickets...";
        eventNotice.textContent = "";

        try {
            const response = await fetch("/api/bookings/guest-hold/", {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfInput.value
                },
                body: JSON.stringify({
                    show_id: eventShowId,
                    seat_ids: seatIds
                })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Unable to hold your selected tickets."
                );
            }

            const storageKey =
                `flexi_event_selection_${eventShowId}`;

            sessionStorage.setItem(
                storageKey,
                JSON.stringify(seatIds)
            );

            const next = encodeURIComponent(
                window.location.pathname + window.location.search
            );

            window.location.href =
                `${window.FLEXI_EVENT_LOGIN_URL}?next=${next}`;

        } catch (error) {
            console.error("Guest event ticket hold error:", error);

            eventNotice.textContent = error.message;

            await loadEventTickets();

        } finally {
            eventContinueButton.disabled = false;
            eventContinueButton.textContent = "Continue";
        }

        return;
    }
    if (tickets.length !== eventRequestedTickets) {

        eventNotice.textContent =
            `Please select exactly ${eventRequestedTickets} tickets.`;

        return;
    }

    const csrfInput = document.querySelector(
        '#event-csrf-form [name="csrfmiddlewaretoken"]'
    );

    if (!csrfInput) {

        eventNotice.textContent =
            "Security token missing. Please refresh the page.";

        return;
    }

    eventContinueButton.disabled = true;
    eventContinueButton.textContent = "Creating booking...";

    eventNotice.textContent = "";

    try {

        const response = await fetch("/api/bookings/", {

            method: "POST",

            credentials: "same-origin",

            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfInput.value
            },

            body: JSON.stringify({
                show: eventShowId,
                seat_ids: tickets.map(ticket => ticket.id)
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.detail || JSON.stringify(data)
            );
        }

        window.location.href =
            `/checkout/${data.id}/`;

    } catch (error) {

        console.error("Event booking error:", error);

        eventNotice.textContent = error.message;

        await loadEventTickets();

    } finally {

        eventContinueButton.textContent = "Continue";

        updateEventSummary();
    }
}


/* ==========================================
   INITIALIZE
========================================== */

if (
    eventShowId &&
    eventLayout &&
    eventSelectedContainer &&
    eventContinueButton
) {

    eventContinueButton.addEventListener(
        "click",
        createEventBooking
    );

    connectEventWebSocket();
}
