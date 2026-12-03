
//Store facility data
let facilities = [];

//Get HTML elements by ID
const $ = id => document.getElementById(id);

//Calculate occupancy percentage
const percent = f => {
    if (f.current === null || f.capacity <= 0) {
        return null;
    }

    return Math.round(f.current / f.capacity * 100);
};

//Determine occupancy level
const level = f => {
    let p = percent(f);

    return p === null ? 'closed'
        : p < 40 ? 'low'
        : p < 70 ? 'medium'
        : 'high';
};

const levelLabel = {
    low: 'Low traffic',
    medium: 'Moderate',
    high: 'Busy',
    closed: 'Unavailable'
};


//Display facility cards and dashboard statistics
function render() {

    const q = $('search').value.trim().toLowerCase();
    const filter = $('filter').value;

    const shown = facilities.filter(f =>
        f.name.toLowerCase().includes(q) &&
        (filter === 'all' || level(f) === filter)
    );

    $('facilityGrid').innerHTML = shown.map(f => {

        let p = percent(f);
        let l = level(f);

        return `
            <article class="card">
                <div class="card-top">
                    <h3>${escapeHtml(f.name)}</h3>
                    <span class="tag ${l}">
                        ${levelLabel[l]}
                    </span>
                </div>

                <div class="big">
                    ${p === null ? 'Unavailable' : p + '%'}
                </div>

                <div class="sub">
                    ${p === null
                        ? 'No occupancy reported'
                        : f.current + ' of ' + f.capacity +
                          ' spaces occupied'}
                </div>

                <div class="bar">
                    <div class="fill ${l}"
                         style="width:${p === null ? 0 : Math.min(100, Math.max(0, p))}%">
                    </div>
                </div>
            </article>
        `;

    }).join('') || '<p>No facilities match your search.</p>';

    const open = facilities.filter(f => percent(f) !== null);

    $('areaCount').textContent = facilities.length;

    $('avgOcc').textContent = open.length
        ? Math.round(
            open.reduce((s, f) => s + percent(f), 0) /
            open.length
        ) + '%'
        : '—';

    $('leastCrowded').textContent = open.length
        ? open.reduce((a, b) =>
            percent(a) < percent(b) ? a : b
        ).name
        : '—';
}


//Safely display text inside HTML
function escapeHtml(s) {

    return s.replace(/[&<>"']/g, c => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    }[c]));
}


//Populate the facility dropdown
function renderSelect() {

    const previous = $('predictFacility').value;

    $('predictFacility').innerHTML = facilities.map(f => `
        <option value="${escapeHtml(f.name)}">
            ${escapeHtml(f.name)}
        </option>
    `).join('');

    if (facilities.some(f => f.name === previous)) {
        $('predictFacility').value = previous;
    }
}


//Display historical occupancy for the selected facility
async function drawChart() {

    const facility = $('predictFacility').value;

    if (!facility) {
        $('chart').textContent = 'Select a facility';
        return;
    }

    try {

        const response = await fetch(
            '/api/history/' + encodeURIComponent(facility)
        );

        if (!response.ok) {
            throw new Error('Unable to load historical data');
        }

        const data = await response.json();

        //Ignore outdated requests if the facility changed
        if ($('predictFacility').value !== facility) {
            return;
        }

        $('chart').innerHTML = data.map(item => {

            const hour = item.hour;

            const label =
                (hour % 12 || 12) +
                (hour >= 12 ? 'p' : 'a');

            const value = item.average;

            const height = value === null ? 0 : value;

            const tooltip = value === null
                ? 'No historical data'
                : value + '% average occupancy';

            return `
                <div class="chart-col">
                    <div class="chart-bar"
                         title="${tooltip}"
                         style="height:${height}%;
                         min-height:${value === null ? 0 : 3}px">
                    </div>

                    <span class="chart-label">
                        ${hour % 3 === 0 ? label : ''}
                    </span>
                </div>
            `;

        }).join('');

    } catch (error) {

        console.error(error);

        if ($('predictFacility').value === facility) {
            $('chart').textContent =
                'Historical data unavailable';
        }
    }
}



//Generate an actual machine learning prediction
async function preview() {

    const facility = $('predictFacility').value;
    const date = $('predictDate').value;
    const time = $('predictTime').value;

    const result = $('predictionResult');
    const button = $('predictBtn');

    //Validate user inputs
    if (!facility || !date || !time) {

        result.innerHTML = `
            <strong>Missing information</strong>
            <p>Please select a facility, date, and time.</p>
        `;

        return;
    }

    //Display loading message
    button.disabled = true;
    button.textContent = 'Generating forecast...';

    result.innerHTML = `
        <strong>Analyzing occupancy patterns...</strong>
        <p>Generating your machine learning forecast.</p>
    `;

    try {

        //Prepare prediction inputs
        const params = new URLSearchParams({
            facility: facility,
            date: date,
            time: time
        });

        //Request prediction from Flask
        const response = await fetch(
            '/api/predict?' + params.toString()
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.error || 'Prediction failed'
            );
        }

        const prediction = data.predicted_occupancy;

        //Determine occupancy color
        const trafficLevel = prediction < 40
            ? 'low'
            : prediction < 70
            ? 'medium'
            : 'high';

        //Display the actual machine learning prediction
        result.innerHTML = `

            <div style="font-size:12px;
                        color:#80632d;
                        font-weight:800">
                EXPERIMENTAL ML FORECAST
            </div>

            <strong>${prediction}% occupied</strong>

            <span class="tag ${trafficLevel}">
                ${escapeHtml(data.level)}
            </span>

            <div class="bar" style="margin-top:12px">
                <div class="fill ${trafficLevel}"
                     style="width:${prediction}%">
                </div>
            </div>

            <p>
                ${escapeHtml(data.facility)} ·
                ${escapeHtml(data.date)} at
                ${escapeHtml(data.time)}
            </p>

            <p>
                Model: ${escapeHtml(data.model)}
                <br>
                Training dates: ${data.training_dates}
                <br>
                Test MAE: ${data.model_mae} percentage points
            </p>

            <p style="font-size:12px">
                Experimental forecast based on limited
                historical data. Actual occupancy may differ.
            </p>
        `;

    } catch (error) {

        console.error(error);

        result.innerHTML = `
            <strong>Prediction unavailable</strong>
            <p>${escapeHtml(error.message)}</p>
        `;

    } finally {

        button.disabled = false;
        button.textContent = 'Generate forecast';
    }
}



//Retrieve actual occupancy data from Flask
async function loadFacilities() {

    const status = $('dataStatus');

    try {

        const response = await fetch('/api/facilities');

        if (!response.ok) {
            throw new Error('Unable to retrieve occupancy data');
        }

        facilities = await response.json();

        //Update dashboard
        render();

        //Update facility dropdown
        renderSelect();

        //Update historical occupancy chart
        drawChart();

        console.log('Actual occupancy data loaded');

        if (status) {
            status.textContent =
                'Latest collected occupancy data';
        }

    } catch (error) {

        console.error('Error:', error);

        if (status) {
            status.textContent =
                'Unable to refresh occupancy data';
        }
    }
}


//Search functionality
$('search').addEventListener('input', render);

//Occupancy filter functionality
$('filter').addEventListener('change', render);

//Prediction button functionality
$('predictBtn').addEventListener('click', preview);

//Update chart when a different facility is selected
$('predictFacility').addEventListener('change', drawChart);


//Set the default date using West Lafayette local time
const today = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Indiana/Indianapolis',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
}).format(new Date());

$('predictDate').min = today;
$('predictDate').value = today;


//Update footer year
$('year').textContent = new Date().getFullYear();


//Load data when the website opens
loadFacilities();

//Refresh occupancy and historical data every minute
setInterval(loadFacilities, 60000);

