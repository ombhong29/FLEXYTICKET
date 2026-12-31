const showId = window.FLEXI_SHOW_ID;
const bookingId = window.FLEXI_BOOKING_ID;
const requiredSeats = window.FLEXI_REQUIRED_SEATS;


const selectedSeats = new Map();
const seatsById = new Map();
const buttonsById = new Map();

const layout = document.getElementById("layout");
const selectedContainer = document.getElementById("selected-seats");
const totalElement = document.getElementById("total");
const continueButton = document.getElementById("continue-btn");
const notice = document.getElementById("notice");

function updateSummary() {
    const seats = [...selectedSeats.values()];

    const total = seats.reduce(
        (sum, seat) => sum + Number(seat.price), 0
    );

    selectedContainer.innerHTML = "";

    if (!seats.length) {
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

    continueButton.disabled = seats.length !== requiredSeats;
}

function paintSeat(seat) {
    const button = buttonsById.get(seat.id);
    if (!button) return;

    button.className = "seat-button";

    if (seat.status !== "AVAILABLE") {
        button.classList.add("unavailable");
        button.disabled = true;
    } else if (selectedSeats.has(seat.id)) {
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
        if (selectedSeats.size >= requiredSeats) {
            notice.textContent =
                `You can select exactly ${requiredSeats} seats.`;
            return;
        }

        selectedSeats.set(seat.id, seat);
    }

    notice.textContent = "";

    paintSeat(seat);
    updateSummary();
}

function renderSeats(seats) {
    if (!layout) return;

    layout.innerHTML = "";

    buttonsById.clear();
    seatsById.clear();

    // Preserve valid selections.
    for (const [id] of selectedSeats) {
        const updatedSeat = seats.find(
            seat => seat.id === id &&
                    seat.status === "AVAILABLE"
        );

        if (!updatedSeat) {
            selectedSeats.delete(id);
        } else {
            selectedSeats.set(id, updatedSeat);
        }
    }

    const categoryStrip =
        document.getElementById("categoryStrip");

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

    // Desired category order.
    const categoryOrder = [
    "Recliner",
    "Prime Plus",
    "Prime",
    "Regular",
    "Premium",
    "Classic",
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
    orderedCategories.forEach(
        ([categoryName, categorySeats]) => {

            // Category price card.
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

            // Category seat section.
            const section = document.createElement("div");
            section.className = "ft-seat-category";

            const heading = document.createElement("h4");
            heading.className = "ft-seat-category-title";
            heading.textContent = categoryName;

            section.appendChild(heading);

            // Group seats by row.
            const rows = new Map();

            categorySeats.forEach(seat => {
                if (!rows.has(seat.row)) {
                    rows.set(seat.row, []);
                }

                rows.get(seat.row).push(seat);
            });

            // Render rows.
            // Render rows - same arrangement as normal seat page.
            rows.forEach((rowSeats, rowName) => {

                    rowSeats.sort(
                        (a, b) => a.number - b.number
                    );

                    const row = document.createElement("div");
                    row.className = "seat-row";

                    const label = document.createElement("span");
                    label.className = "row-label";
                    label.textContent = rowName;

                    row.appendChild(label);

                    rowSeats.forEach(seat => {
                        const button =
                            document.createElement("button");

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

                    section.appendChild(row);
                });

            layout.appendChild(section);
        }
    );

    updateSummary();
}

async function loadSeats() {
    try {
        const response = await fetch(`/api/shows/${showId}/seats/`);

        if (!response.ok) {
            throw new Error("Unable to load new show seats.");
        }

        const seats = await response.json();
        renderSeats(seats);

    } catch (error) {
        console.error(error);
        notice.textContent = error.message;
        layout.textContent = "Unable to load seats. Please refresh.";
    }
}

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
            notice.textContent =
                `Seat ${seat.row}${seat.number} is no longer available.`;
        }

        paintSeat(seat);
    }

    updateSummary();
}

let socket;

function connectWebSocket() {
    const protocol =
        window.location.protocol === "https:" ? "wss" : "ws";

    socket = new WebSocket(
        `${protocol}://${window.location.host}/ws/shows/${showId}/seats/`
    );

    socket.onmessage = event => {
        try {
            const message = JSON.parse(event.data);

            if (message.type === "seats") {
                applyLiveUpdates(message.seats);
            }
        } catch (error) {
            console.error("WebSocket message error:", error);
        }
    };

    socket.onclose = () => {
        setTimeout(connectWebSocket, 3000);
    };

    socket.onerror = error => {
        console.error("WebSocket error:", error);
        socket.close();
    };
}

async function confirmReschedule() {
    const seats = [...selectedSeats.values()];

    if (seats.length !== requiredSeats) {
        notice.textContent =
            `Please select exactly ${requiredSeats} seats.`;
        return;
    }

    const csrfToken = document.querySelector(
        '#csrf-form [name="csrfmiddlewaretoken"]'
    ).value;

    continueButton.disabled = true;
    continueButton.textContent = "Rescheduling...";

    try {
        const response = await fetch(
            `/api/bookings/${bookingId}/reschedule/`,
            {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken
                },
                body: JSON.stringify({
                    new_show: showId,
                    seat_ids: seats.map(seat => seat.id)
                })
            }
        );

        const responseText = await response.text();

        console.log("Reschedule HTTP status:", response.status);
        console.log("Reschedule response URL:", response.url);
        console.log("Reschedule response:", responseText);

        let data;

        try {
            data = JSON.parse(responseText);
        } catch (error) {
            throw new Error(
                `Invalid server response. HTTP status: ${response.status}. Check browser console.`
            );
        }

        if (!response.ok) {
            throw new Error(data.detail || JSON.stringify(data));
        }

        notice.textContent = "Booking rescheduled successfully!";

        window.location.href = "/my-bookings/";

    } catch (error) {
        console.error("Reschedule error:", error);
        notice.textContent = error.message;
        await loadSeats();

    } finally {
        continueButton.textContent = "Confirm Reschedule";
        updateSummary();
    }
}

continueButton.addEventListener("click", confirmReschedule);

loadSeats();
connectWebSocket();