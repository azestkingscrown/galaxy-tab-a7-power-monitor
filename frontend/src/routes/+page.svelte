<script>
	import '../app.css';
	import { onMount, onDestroy } from 'svelte';
	import Chart from 'chart.js/auto';

	let data = {
		last_update: '--',
		today_wh: 0,
		month_kwh: 0,
		month_cost: 0,
		now_power: 0,
		now_battery: 0,
		now_status: 'Unknown',
		now_voltage: 0,
		now_current_ma: 0,
		daily_labels: [],
		daily_values: [],
		rt_labels: [],
		rt_values: []
	};

	let loading = true;
	let refreshing = false;
	let errorMsg = '';
	let timer;

	let dailyCanvas;
	let realtimeCanvas;
	let dailyChart;
	let realtimeChart;

	const FONT_MONO = "'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace";

	function baseChartOptions(unit) {
		return {
			responsive: true,
			maintainAspectRatio: false,
			animation: { duration: 250 },
			interaction: {
				mode: 'index',
				intersect: false
			},
			plugins: {
				legend: { display: false },
				tooltip: {
					backgroundColor: '#121212',
					titleColor: '#eceae6',
					bodyColor: '#e5a93c',
					borderColor: '#3a3a3a',
					borderWidth: 1,
					cornerRadius: 4,
					padding: 10,
					titleFont: { family: FONT_MONO, size: 11 },
					bodyFont: { family: FONT_MONO, size: 12 },
					callbacks: {
						label: (ctx) => ` ${ctx.parsed.y} ${unit}`
					}
				}
			},
			scales: {
				x: {
					grid: {
						color: '#1e1e1e',
						drawTicks: false
					},
					border: { color: '#262626' },
					ticks: {
						color: '#8a8784',
						font: { family: FONT_MONO, size: 11 },
						maxRotation: 0,
						autoSkip: true,
						maxTicksLimit: 10
					}
				},
				y: {
					beginAtZero: true,
					grid: {
						color: '#1e1e1e',
						drawTicks: false
					},
					border: { color: '#262626' },
					ticks: {
						color: '#8a8784',
						font: { family: FONT_MONO, size: 11 }
					}
				}
			}
		};
	}

	function renderCharts() {
		if (!dailyCanvas || !realtimeCanvas) return;

		if (!dailyChart) {
			dailyChart = new Chart(dailyCanvas.getContext('2d'), {
				type: 'bar',
				data: {
					labels: data.daily_labels,
					datasets: [
						{
							label: 'Wh',
							data: data.daily_values,
							backgroundColor: 'rgba(56, 189, 248, 0.75)',
							hoverBackgroundColor: '#38bdf8',
							borderColor: '#38bdf8',
							borderWidth: 1,
							borderRadius: 2
						}
					]
				},
				options: baseChartOptions('Wh')
			});
		} else {
			dailyChart.data.labels = data.daily_labels;
			dailyChart.data.datasets[0].data = data.daily_values;
			dailyChart.update();
		}

		if (!realtimeChart) {
			realtimeChart = new Chart(realtimeCanvas.getContext('2d'), {
				type: 'line',
				data: {
					labels: data.rt_labels,
					datasets: [
						{
							label: 'W',
							data: data.rt_values,
							borderColor: '#e5a93c',
							backgroundColor: 'rgba(229, 169, 60, 0.1)',
							borderWidth: 1.5,
							fill: true,
							tension: 0.25,
							pointRadius: 0,
							pointHoverRadius: 3,
							pointHoverBackgroundColor: '#e5a93c'
						}
					]
				},
				options: baseChartOptions('W')
			});
		} else {
			realtimeChart.data.labels = data.rt_labels;
			realtimeChart.data.datasets[0].data = data.rt_values;
			realtimeChart.update();
		}
	}

	async function fetchData(isManual = false) {
		if (isManual) refreshing = true;
		try {
			const res = await fetch('/api/data');
			const json = await res.json();
			if (!res.ok || json.error) {
				errorMsg = json.error || `HTTP ${res.status}`;
			} else {
				errorMsg = '';
				data = { ...data, ...json };
				renderCharts();
			}
		} catch (err) {
			errorMsg = 'API 연결 실패: ' + err.message;
		} finally {
			loading = false;
			refreshing = false;
		}
	}

	onMount(() => {
		fetchData();
		timer = setInterval(() => fetchData(false), 30000);
	});

	onDestroy(() => {
		if (timer) clearInterval(timer);
		if (dailyChart) dailyChart.destroy();
		if (realtimeChart) realtimeChart.destroy();
	});

	$: statusClass =
		data.now_status === 'Charging'
			? 'status-charging'
			: data.now_status === 'Full'
				? 'status-full'
				: 'status-discharging';
</script>

<main class="shell">
	<header class="topbar">
		<div class="brand">
			<span class="title">power_monitor</span>
			<span class="sep">::</span>
			<span class="host">galaxy-tab-a7 (chroot-ubuntu)</span>
		</div>

		<div class="meta">
			<span class="live-badge">[LIVE 30s]</span>
			<span class="timestamp">updated: {data.last_update}</span>
			<button class="btn" on:click={() => fetchData(true)} disabled={refreshing}>
				{refreshing ? '[...]' : '[refresh]'}
			</button>
		</div>
	</header>

	{#if errorMsg}
		<div class="alert">
			<span>[!]</span>
			<span>{errorMsg}</span>
		</div>
	{/if}

	<section class="metrics-grid">
		<article class="panel">
			<div class="panel-head">
				<span class="marker">[+]</span>
				<span>TODAY_USAGE</span>
			</div>
			<div class="metric-value cyan tabular">
				{loading ? '--' : data.today_wh.toFixed(1)}
				<span class="unit">Wh</span>
			</div>
			<div class="metric-sub tabular">
				{(data.today_wh / 1000).toFixed(3)} kWh
			</div>
		</article>

		<article class="panel">
			<div class="panel-head">
				<span class="marker">[+]</span>
				<span>MONTH_TOTAL</span>
			</div>
			<div class="metric-value green tabular">
				{loading ? '--' : data.month_kwh.toFixed(2)}
				<span class="unit">kWh</span>
			</div>
			<div class="metric-sub tabular">
				est. ~{Math.round(data.month_cost).toLocaleString('ko-KR')} KRW (120원/kWh)
			</div>
		</article>

		<article class="panel">
			<div class="panel-head">
				<span class="marker">[+]</span>
				<span>REALTIME_DRAW</span>
				<span class="status-tag {statusClass}">[{data.now_status}]</span>
			</div>
			<div class="metric-value amber tabular">
				{loading ? '--' : data.now_power.toFixed(2)}
				<span class="unit">W</span>
			</div>
			<div class="metric-sub tabular">
				bat {data.now_battery}% | {data.now_voltage.toFixed(2)}V | {data.now_current_ma >= 0 ? '+' : ''}{data.now_current_ma.toFixed(0)}mA
			</div>
		</article>
	</section>

	<section class="charts-stack">
		<article class="panel chart-panel">
			<div class="panel-head">
				<span class="marker">[*]</span>
				<span>DAILY_ENERGY_7D (Wh)</span>
			</div>
			<div class="canvas-wrap">
				<canvas bind:this={dailyCanvas}></canvas>
			</div>
		</article>

		<article class="panel chart-panel">
			<div class="panel-head">
				<span class="marker">[*]</span>
				<span>REALTIME_POWER_TRACE (W / recent 144 pts)</span>
			</div>
			<div class="canvas-wrap">
				<canvas bind:this={realtimeCanvas}></canvas>
			</div>
		</article>
	</section>

	<footer class="foot">
		<span>source: ~/power_log.csv</span>
		<span>filter: power_w &lt;= 30.0W</span>
	</footer>
</main>

<style>
	.shell {
		max-width: 1120px;
		margin: 0 auto;
		padding: 24px 20px 36px;
	}

	.topbar {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: center;
		gap: 12px;
		padding-bottom: 16px;
		margin-bottom: 20px;
		border-bottom: 1px solid var(--border);
	}

	.brand {
		display: flex;
		align-items: center;
		gap: 8px;
		font-size: 0.95rem;
		font-weight: 600;
	}

	.title {
		color: var(--ink);
	}

	.sep {
		color: var(--ink-dim);
	}

	.host {
		color: var(--ink-muted);
		font-weight: 400;
	}

	.meta {
		display: flex;
		align-items: center;
		gap: 12px;
		flex-wrap: wrap;
		font-size: 0.8rem;
		color: var(--ink-muted);
	}

	.live-badge {
		display: inline-flex;
		align-items: center;
		padding: 2px 8px;
		border: 1px solid var(--border-strong);
		border-radius: var(--radius);
		color: var(--green);
		background: var(--surface);
	}

	.btn {
		background: var(--surface);
		color: var(--ink);
		border: 1px solid var(--border-strong);
		border-radius: var(--radius);
		padding: 4px 10px;
		font-family: inherit;
		font-size: 0.8rem;
		cursor: pointer;
		transition: border-color 0.15s, background-color 0.15s;
	}

	.btn:hover:not(:disabled) {
		background: var(--surface-hover);
		border-color: var(--ink-muted);
	}

	.btn:disabled {
		opacity: 0.5;
		cursor: wait;
	}

	.alert {
		display: flex;
		gap: 10px;
		padding: 10px 14px;
		margin-bottom: 18px;
		border: 1px solid var(--red);
		border-radius: var(--radius);
		background: rgba(248, 113, 113, 0.08);
		color: var(--red);
		font-size: 0.85rem;
	}

	.metrics-grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
		gap: 14px;
		margin-bottom: 16px;
	}

	.panel {
		background: var(--surface);
		border: 1px solid var(--border);
		border-radius: var(--radius);
		padding: 16px 18px;
	}

	.panel-head {
		display: flex;
		align-items: center;
		gap: 8px;
		font-size: 0.78rem;
		letter-spacing: 0.04em;
		color: var(--ink-muted);
		margin-bottom: 12px;
	}

	.marker {
		color: var(--ink-dim);
	}

	.status-tag {
		margin-left: auto;
		font-size: 0.75rem;
	}

	.status-charging {
		color: var(--green);
	}

	.status-full {
		color: var(--cyan);
	}

	.status-discharging {
		color: var(--accent);
	}

	.metric-value {
		font-size: 1.9rem;
		font-weight: 700;
		line-height: 1.15;
		margin-bottom: 6px;
	}

	.unit {
		font-size: 0.95rem;
		font-weight: 500;
		color: var(--ink-muted);
	}

	.metric-sub {
		font-size: 0.8rem;
		color: var(--ink-muted);
	}

	.tabular {
		font-variant-numeric: tabular-nums;
	}

	.cyan {
		color: var(--cyan);
	}

	.green {
		color: var(--green);
	}

	.amber {
		color: var(--accent);
	}

	.charts-stack {
		display: flex;
		flex-direction: column;
		gap: 14px;
	}

	.chart-panel {
		padding-bottom: 18px;
	}

	.canvas-wrap {
		position: relative;
		height: 240px;
		width: 100%;
	}

	.foot {
		display: flex;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: 8px;
		margin-top: 20px;
		padding-top: 12px;
		border-top: 1px solid var(--border);
		font-size: 0.75rem;
		color: var(--ink-dim);
	}
</style>
