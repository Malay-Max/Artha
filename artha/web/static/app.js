// Artha Web Dashboard Client Application

let currentTab = 'overview';
let currentMonth = new Date().getMonth() + 1;
let currentYear = new Date().getFullYear();

let txOffset = 0;
const txLimit = 15;
let txSelectedTag = '';

// Chart.js instances
let categoryChart = null;
let trendsChart = null;
let dailyChart = null;

// Cache data
let accountsCache = [];
let categoriesCache = [];
let tagsCache = [];
let recurringFilter = 'all'; // 'all' or 'active'

// Helper for cache-busted fetch
async function apiFetch(url) {
  const sep = url.includes('?') ? '&' : '?';
  const noCacheUrl = `${url}${sep}_t=${Date.now()}`;
  const res = await fetch(noCacheUrl, {
    cache: 'no-store',
    headers: {
      'Cache-Control': 'no-cache, no-store, must-revalidate',
      'Pragma': 'no-cache',
      'Expires': '0',
    },
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: ${res.statusText}`);
  }
  return await res.json();
}

// ==================== INITIALIZATION ====================
document.addEventListener('DOMContentLoaded', () => {
  initTheme();
  initPeriodSelector();
  initNavigation();
  initModals();
  initTxFilters();
  initRecurringFilters();
  initAutoSync();

  // Initial load
  loadDashboardData();
});

function initTheme() {
  const saved = localStorage.getItem('artha_theme');
  if (saved === 'light') {
    document.documentElement.classList.remove('dark');
  } else {
    document.documentElement.classList.add('dark');
  }

  const btnTheme = document.getElementById('btn-theme');
  if (btnTheme) {
    btnTheme.addEventListener('click', () => {
      document.documentElement.classList.toggle('dark');
      const isDark = document.documentElement.classList.contains('dark');
      localStorage.setItem('artha_theme', isDark ? 'dark' : 'light');
      if (categoryChart) categoryChart.update();
      if (trendsChart) trendsChart.update();
      if (dailyChart) dailyChart.update();
    });
  }
}

function initPeriodSelector() {
  const monthSelect = document.getElementById('period-month');
  const yearSelect = document.getElementById('period-year');

  if (monthSelect) monthSelect.value = currentMonth;
  if (yearSelect) yearSelect.value = currentYear;

  const onPeriodChange = () => {
    if (monthSelect) currentMonth = parseInt(monthSelect.value);
    if (yearSelect) currentYear = parseInt(yearSelect.value);
    loadDashboardData();
  };

  if (monthSelect) monthSelect.addEventListener('change', onPeriodChange);
  if (yearSelect) yearSelect.addEventListener('change', onPeriodChange);

  // Refresh button: spin only the inner icon, guaranteed timeout
  const btnRefresh = document.getElementById('btn-refresh');
  if (btnRefresh) {
    btnRefresh.addEventListener('click', async () => {
      const icon = btnRefresh.querySelector('svg') || btnRefresh.querySelector('i');
      if (icon) icon.classList.add('rotating');
      try {
        await loadDashboardData();
      } catch (err) {
        console.error('Refresh error:', err);
      } finally {
        setTimeout(() => {
          const curIcon = btnRefresh.querySelector('svg') || btnRefresh.querySelector('i');
          if (curIcon) curIcon.classList.remove('rotating');
        }, 500);
      }
    });
  }
}

function initAutoSync() {
  // Auto-sync whenever user returns to browser tab from Telegram
  window.addEventListener('focus', () => {
    loadDashboardData();
  });

  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) {
      loadDashboardData();
    }
  });

  // Background sync every 15 seconds
  setInterval(() => {
    if (!document.hidden) {
      loadDashboardData();
    }
  }, 15000);
}

function initNavigation() {
  document.querySelectorAll('.nav-tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      switchTab(btn.dataset.tab);
    });
  });
}

function switchTab(tabId) {
  currentTab = tabId;
  document.querySelectorAll('.nav-tab').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.tab === tabId);
  });
  document.querySelectorAll('.tab-pane').forEach((pane) => {
    pane.classList.toggle('active', pane.id === `tab-${tabId}`);
  });

  if (tabId === 'analytics') loadAnalyticsTab();
  if (tabId === 'accounts') loadAccountsTab();
  if (tabId === 'transactions') loadTransactionsTab();
  if (tabId === 'recurring') loadRecurringTab();
  if (tabId === 'budgets') loadBudgetsTab();
  if (tabId === 'debts') loadDebtsTab();

  if (window.lucide) lucide.createIcons();
}

function formatINR(val) {
  if (val === undefined || val === null || isNaN(val)) return '₹0.00';
  const isNeg = val < 0;
  const absVal = Math.abs(val);
  const formatted = new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(absVal);

  return isNeg ? `-${formatted}` : formatted;
}

// ==================== DASHBOARD DATA LOADING ====================

async function loadDashboardData() {
  try {
    const [overviewData, accountsData, categoriesData, tagsData] = await Promise.all([
      apiFetch(`/api/overview?month=${currentMonth}&year=${currentYear}`),
      apiFetch('/api/accounts'),
      apiFetch('/api/categories?type=expense'),
      apiFetch('/api/tags'),
    ]);

    accountsCache = accountsData.accounts || [];
    categoriesCache = categoriesData.categories || [];
    tagsCache = tagsData.tags || [];

    updateFilterDropdowns();
    renderOverview(overviewData);

    if (currentTab === 'analytics') await loadAnalyticsTab();
    if (currentTab === 'accounts') await loadAccountsTab();
    if (currentTab === 'transactions') await loadTransactionsTab();
    if (currentTab === 'recurring') await loadRecurringTab();
    if (currentTab === 'budgets') await loadBudgetsTab();
    if (currentTab === 'debts') await loadDebtsTab();
  } catch (err) {
    console.error('Failed to load dashboard data:', err);
  }
}

function updateFilterDropdowns() {
  const accSel = document.getElementById('tx-filter-account');
  if (accSel) {
    const curVal = accSel.value;
    accSel.innerHTML = '<option value="">All Accounts</option>';
    accountsCache.forEach((acc) => {
      accSel.innerHTML += `<option value="${acc.id}">${acc.name}</option>`;
    });
    accSel.value = curVal;
  }

  const catSel = document.getElementById('tx-filter-category');
  if (catSel) {
    const curVal = catSel.value;
    catSel.innerHTML = '<option value="">All Categories</option>';
    categoriesCache.forEach((cat) => {
      catSel.innerHTML += `<option value="${cat.id}">${cat.icon ? cat.icon + ' ' : ''}${cat.name}</option>`;
      if (cat.children) {
        cat.children.forEach((sub) => {
          catSel.innerHTML += `<option value="${sub.id}">— ${sub.name}</option>`;
        });
      }
    });
    catSel.value = curVal;
  }

  // Tags Filter Bar
  const tagsBar = document.getElementById('tx-tags-bar');
  if (tagsBar) {
    tagsBar.innerHTML = '<span class="text-[11px] text-slate-400 font-medium mr-1">Tags:</span>';
    tagsBar.innerHTML += `
      <button onclick="filterByTag('')" class="px-2 py-0.5 rounded-full text-[10px] font-semibold transition cursor-pointer ${!txSelectedTag ? 'bg-brand-500 text-white' : 'bg-slate-200 dark:bg-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-300'}">
        All
      </button>
    `;
    tagsCache.forEach((t) => {
      const isSel = txSelectedTag === t.name;
      tagsBar.innerHTML += `
        <button onclick="filterByTag('${t.name}')" class="px-2 py-0.5 rounded-full text-[10px] font-semibold transition cursor-pointer ${isSel ? 'bg-brand-500 text-white' : 'bg-slate-200 dark:bg-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-300'}">
          #${t.name} <span class="opacity-60 text-[9px]">(${t.usage_count})</span>
        </button>
      `;
    });
  }
}

function filterByTag(tagName) {
  txSelectedTag = tagName;
  txOffset = 0;
  updateFilterDropdowns();
  loadTransactionsTab();
}

// ==================== TAB 1: OVERVIEW RENDERING ====================

function renderOverview(data) {
  const nw = data.net_worth || {};
  const summary = data.summary || {};
  const budgets = data.budgets || [];
  const recentTxs = data.recent_transactions || [];
  const upcomingCount = data.upcoming_bills_count || 0;

  // 1. KPI Cards
  const elNw = document.getElementById('kpi-net-worth');
  if (elNw) elNw.textContent = formatINR(nw.net_worth);
  const elAssets = document.getElementById('kpi-assets');
  if (elAssets) elAssets.textContent = formatINR(nw.total_assets);
  const elLiab = document.getElementById('kpi-liabilities');
  if (elLiab) elLiab.textContent = formatINR(nw.total_liabilities);

  const elExp = document.getElementById('kpi-expense');
  if (elExp) elExp.textContent = formatINR(summary.total_expenses);
  const elTxCount = document.getElementById('kpi-tx-count');
  if (elTxCount) elTxCount.textContent = summary.transaction_count || 0;

  const elInc = document.getElementById('kpi-income');
  if (elInc) elInc.textContent = formatINR(summary.total_income);
  const elSavVal = document.getElementById('kpi-savings-val');
  if (elSavVal) elSavVal.textContent = formatINR(summary.savings);
  const elSavRate = document.getElementById('kpi-savings-rate');
  if (elSavRate) elSavRate.textContent = `${(summary.savings_rate || 0).toFixed(1)}%`;

  // Upcoming Bills Banner
  const banner = document.getElementById('overview-upcoming-banner');
  const bannerText = document.getElementById('overview-upcoming-text');
  if (banner && bannerText) {
    if (upcomingCount > 0) {
      banner.classList.remove('hidden');
      bannerText.textContent = `You have ${upcomingCount} upcoming bill${upcomingCount > 1 ? 's' : ''} scheduled in the next 30 days.`;
    } else {
      banner.classList.add('hidden');
    }
  }

  // Overall Budget status
  const overallBudget = budgets.find((b) => b.category_id === null) || budgets[0];
  const elBudPercent = document.getElementById('kpi-budget-percent');
  const elBudBar = document.getElementById('kpi-budget-bar');
  const elBudBadge = document.getElementById('kpi-budget-badge');
  const elDailyBurn = document.getElementById('kpi-daily-burn-val');

  if (overallBudget) {
    if (elBudPercent) elBudPercent.textContent = `${Math.round(overallBudget.percentage)}%`;
    if (elBudBar) elBudBar.style.width = `${Math.min(overallBudget.percentage, 100)}%`;

    if (elBudBadge) {
      elBudBadge.textContent = overallBudget.status === 'exceeded' ? 'Exceeded' : overallBudget.status === 'warning' ? 'Warning' : 'On Track';
      elBudBadge.className = `px-2 py-0.5 rounded text-xs font-bold uppercase tracking-wider ${
        overallBudget.status === 'exceeded'
          ? 'bg-rose-500/10 text-rose-500 border border-rose-500/20'
          : overallBudget.status === 'warning'
          ? 'bg-amber-500/10 text-amber-500 border border-amber-500/20'
          : 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20'
      }`;
    }

    if (elDailyBurn) elDailyBurn.textContent = `${formatINR(overallBudget.daily_remaining)}/day`;
  } else {
    if (elBudPercent) elBudPercent.textContent = 'N/A';
    if (elBudBar) elBudBar.style.width = '0%';
    if (elDailyBurn) elDailyBurn.textContent = 'No budget set';
  }

  // 2. Donut Chart
  renderCategoryDonut(data.top_categories || []);

  // 3. Trends Chart
  fetchTrendsAndRender();

  // 4. Quick Accounts
  renderQuickAccounts(nw.assets || [], nw.liabilities || []);

  // 5. Recent Transactions
  renderRecentTransactions(recentTxs);

  if (window.lucide) lucide.createIcons();
}

function renderCategoryDonut(categories) {
  const canvas = document.getElementById('chart-category-donut');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const emptyEl = document.getElementById('donut-empty');

  if (!categories || categories.length === 0) {
    if (emptyEl) emptyEl.classList.remove('hidden');
    if (categoryChart) categoryChart.destroy();
    return;
  }
  if (emptyEl) emptyEl.classList.add('hidden');

  const labels = categories.map((c) => c.name);
  const values = categories.map((c) => c.amount);
  const colors = [
    '#10b981', '#3b82f6', '#f59e0b', '#ec4899', '#8b5cf6',
    '#14b8a6', '#f97316', '#6366f1', '#06b6d4', '#84cc16'
  ];

  if (categoryChart) categoryChart.destroy();

  categoryChart = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: labels,
      datasets: [{
        data: values,
        backgroundColor: colors.slice(0, labels.length),
        borderWidth: 0,
        hoverOffset: 6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: window.innerWidth < 640 ? 'bottom' : 'right',
          labels: {
            boxWidth: 10,
            font: { family: '"Plus Jakarta Sans"', size: 11, weight: '500' },
            color: document.documentElement.classList.contains('dark') ? '#cbd5e1' : '#475569',
            padding: 8,
          },
        },
        tooltip: {
          callbacks: {
            label: (ctx) => ` ${ctx.label}: ${formatINR(ctx.raw)} (${((ctx.raw / values.reduce((a, b) => a + b, 0)) * 100).toFixed(1)}%)`,
          },
        },
      },
      cutout: '70%',
    },
  });
}

async function fetchTrendsAndRender() {
  const canvas = document.getElementById('chart-trends');
  if (!canvas) return;

  try {
    const data = await apiFetch('/api/analytics?months=6');
    const trends = (data.trends || []).slice().reverse();

    const ctx = canvas.getContext('2d');
    if (trendsChart) trendsChart.destroy();

    const labels = trends.map((t) => t.month);
    const incomeData = trends.map((t) => t.income);
    const expenseData = trends.map((t) => t.expense);

    const isDark = document.documentElement.classList.contains('dark');
    const textColor = isDark ? '#94a3b8' : '#64748b';
    const gridColor = isDark ? '#1f293d' : '#f1f5f9';

    trendsChart = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: labels,
        datasets: [
          {
            label: 'Income',
            data: incomeData,
            backgroundColor: '#10b981',
            borderRadius: 6,
            barPercentage: 0.6,
          },
          {
            label: 'Expense',
            data: expenseData,
            backgroundColor: '#ef4444',
            borderRadius: 6,
            barPercentage: 0.6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: 'top',
            align: 'end',
            labels: {
              boxWidth: 10,
              color: textColor,
              font: { family: '"Plus Jakarta Sans"', size: 11 },
            },
          },
          tooltip: {
            callbacks: {
              label: (ctx) => ` ${ctx.dataset.label}: ${formatINR(ctx.raw)}`,
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { color: textColor, font: { family: '"Plus Jakarta Sans"', size: 10 } },
          },
          y: {
            grid: { color: gridColor },
            ticks: {
              color: textColor,
              font: { family: '"JetBrains Mono"', size: 10 },
              callback: (val) => `₹${val >= 1000 ? val / 1000 + 'k' : val}`,
            },
          },
        },
      },
    });
  } catch (err) {
    console.error('Trends error:', err);
  }
}

function renderQuickAccounts(assets, liabilities) {
  const container = document.getElementById('overview-accounts-list');
  if (!container) return;
  container.innerHTML = '';

  const all = [...assets, ...liabilities];
  if (all.length === 0) {
    container.innerHTML = '<p class="text-xs text-slate-400">No accounts found.</p>';
    return;
  }

  all.slice(0, 5).forEach((acc) => {
    const isCC = acc.outstanding_dues !== undefined;
    const balance = isCC ? acc.outstanding_dues : acc.balance;
    const balanceText = isCC ? `Dues: ${formatINR(balance)}` : formatINR(balance);
    const balanceColor = isCC ? 'text-rose-500' : 'text-slate-800 dark:text-slate-100';

    container.innerHTML += `
      <div class="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 dark:bg-dark-bg/60 border border-slate-100 dark:border-dark-border">
        <div class="flex items-center gap-2.5 min-w-0 pr-2">
          <div class="w-7 h-7 rounded-lg ${isCC ? 'bg-rose-500/10 text-rose-500' : 'bg-emerald-500/10 text-emerald-500'} flex items-center justify-center flex-shrink-0">
            <i data-lucide="${isCC ? 'credit-card' : 'landmark'}" class="w-3.5 h-3.5"></i>
          </div>
          <span class="text-xs font-semibold tracking-tight text-slate-700 dark:text-slate-200 truncate">${acc.name}</span>
        </div>
        <span class="text-xs font-mono font-bold ${balanceColor} flex-shrink-0">${balanceText}</span>
      </div>
    `;
  });
}

function renderRecentTransactions(txs) {
  const container = document.getElementById('overview-recent-txs');
  if (!container) return;
  container.innerHTML = '';

  if (!txs || txs.length === 0) {
    container.innerHTML = '<p class="text-xs text-slate-400 p-4 text-center">No recent transactions recorded.</p>';
    return;
  }

  txs.forEach((tx) => {
    const isExpense = tx.type === 'expense';
    const isIncome = tx.type === 'income';
    const amountPrefix = isExpense ? '-' : isIncome ? '+' : '';
    const amountColor = isExpense ? 'text-rose-500' : isIncome ? 'text-emerald-500' : 'text-blue-500';

    container.innerHTML += `
      <div class="flex items-center justify-between py-2.5 gap-2">
        <div class="flex items-center gap-2.5 min-w-0">
          <div class="w-7 h-7 sm:w-8 sm:h-8 rounded-lg ${isExpense ? 'bg-rose-500/10 text-rose-500' : isIncome ? 'bg-emerald-500/10 text-emerald-500' : 'bg-blue-500/10 text-blue-500'} flex items-center justify-center flex-shrink-0">
            <i data-lucide="${isExpense ? 'arrow-down-right' : isIncome ? 'arrow-up-right' : 'arrow-left-right'}" class="w-3.5 h-3.5 sm:w-4 sm:h-4"></i>
          </div>
          <div class="min-w-0">
            <div class="text-xs font-semibold text-slate-800 dark:text-slate-100 truncate">${tx.description}</div>
            <div class="text-[10px] sm:text-[11px] text-slate-400 flex flex-wrap items-center gap-1 mt-0.5">
              <span>${tx.date}</span>
              <span>•</span>
              <span class="truncate">${tx.category_name || (tx.type === 'transfer' ? 'Transfer' : 'Uncategorized')}</span>
              <span>•</span>
              <span class="text-slate-500 truncate">${tx.account_name || ''}</span>
            </div>
          </div>
        </div>
        <div class="font-mono text-xs font-bold ${amountColor} flex-shrink-0">${amountPrefix}${formatINR(tx.amount)}</div>
      </div>
    `;
  });
}

// ==================== TAB 2: ANALYTICS ====================

async function loadAnalyticsTab() {
  try {
    const data = await apiFetch(`/api/analytics?month=${currentMonth}&year=${currentYear}`);

    // 1. Daily Spends Chart
    const dailyAvg = data.daily_average || {};
    const elAvg = document.getElementById('analytics-daily-avg');
    if (elAvg) elAvg.textContent = formatINR(dailyAvg.average_daily_spend || 0);
    const elWk = document.getElementById('analytics-weekday-avg');
    if (elWk) elWk.textContent = formatINR(dailyAvg.average_weekday_spend || 0);
    const elWknd = document.getElementById('analytics-weekend-avg');
    if (elWknd) elWknd.textContent = formatINR(dailyAvg.average_weekend_spend || 0);

    renderDailySpendChart(dailyAvg.day_by_day || {});

    // 2. Top Outflows
    const topContainer = document.getElementById('analytics-top-expenses');
    if (topContainer) {
      topContainer.innerHTML = '';
      const topExpenses = data.top_expenses || [];
      if (topExpenses.length === 0) {
        topContainer.innerHTML = '<p class="text-xs text-slate-400">No expenses recorded for this month.</p>';
      } else {
        topExpenses.forEach((item, idx) => {
          topContainer.innerHTML += `
            <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 dark:bg-dark-bg/60 border border-slate-100 dark:border-dark-border text-xs gap-2">
              <div class="flex items-center gap-2 min-w-0">
                <span class="w-5 h-5 rounded-full bg-slate-200 dark:bg-slate-700 text-slate-600 dark:text-slate-300 font-bold flex items-center justify-center text-[10px] flex-shrink-0">${idx + 1}</span>
                <div class="min-w-0">
                  <span class="font-semibold text-slate-800 dark:text-slate-200 block truncate">${item.description}</span>
                  <span class="text-[10px] text-slate-400 block">${item.date} • ${item.category_name || 'General'}</span>
                </div>
              </div>
              <span class="font-mono font-bold text-rose-500 flex-shrink-0">${formatINR(item.amount)}</span>
            </div>
          `;
        });
      }
    }

    // 3. Hierarchical Categories Detail
    const catContainer = document.getElementById('analytics-categories-detailed');
    if (catContainer) {
      catContainer.innerHTML = '';
      const breakdowns = data.category_breakdown || [];
      if (breakdowns.length === 0) {
        catContainer.innerHTML = '<p class="text-xs text-slate-400 col-span-full">No category breakdown data.</p>';
      } else {
        breakdowns.forEach((cat) => {
          let subItems = '';
          if (cat.subcategories && cat.subcategories.length > 0) {
            cat.subcategories.forEach((sub) => {
              subItems += `
                <div class="flex items-center justify-between text-xs py-1 border-t border-slate-100 dark:border-dark-border/50 text-slate-600 dark:text-slate-400">
                  <span class="truncate pr-2">${sub.name}</span>
                  <span class="font-mono flex-shrink-0">${formatINR(sub.amount)} (${sub.percentage.toFixed(0)}%)</span>
                </div>
              `;
            });
          }

          catContainer.innerHTML += `
            <div class="p-4 rounded-xl bg-slate-50 dark:bg-dark-bg/60 border border-slate-100 dark:border-dark-border space-y-2">
              <div class="flex items-center justify-between">
                <span class="font-bold text-sm text-slate-800 dark:text-slate-100 truncate pr-2">${cat.name}</span>
                <span class="font-mono font-bold text-sm text-rose-500 flex-shrink-0">${formatINR(cat.amount)}</span>
              </div>
              <div class="w-full bg-slate-200 dark:bg-slate-700 h-1.5 rounded-full overflow-hidden">
                <div class="bg-brand-500 h-full rounded-full" style="width: ${Math.min(cat.percentage, 100)}%"></div>
              </div>
              <div class="text-[11px] text-slate-400 text-right">${cat.percentage.toFixed(1)}% of total expenses</div>
              ${subItems ? `<div class="pt-1 space-y-1">${subItems}</div>` : ''}
            </div>
          `;
        });
      }
    }

    if (window.lucide) lucide.createIcons();
  } catch (err) {
    console.error('Analytics tab error:', err);
  }
}

function renderDailySpendChart(dayData) {
  const canvas = document.getElementById('chart-daily-spend');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (dailyChart) dailyChart.destroy();

  const labels = Object.keys(dayData).map((d) => d.split('-')[2]);
  const values = Object.values(dayData);

  const isDark = document.documentElement.classList.contains('dark');
  const textColor = isDark ? '#94a3b8' : '#64748b';
  const gridColor = isDark ? '#1f293d' : '#f1f5f9';

  dailyChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [{
        label: 'Daily Outflow',
        data: values,
        backgroundColor: '#10b981',
        borderRadius: 4,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            title: (items) => `Day ${items[0].label}`,
            label: (ctx) => ` Spent: ${formatINR(ctx.raw)}`,
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { color: textColor, font: { family: '"JetBrains Mono"', size: 10 } },
        },
        y: {
          grid: { color: gridColor },
          ticks: {
            color: textColor,
            font: { family: '"JetBrains Mono"', size: 10 },
            callback: (val) => `₹${val}`,
          },
        },
      },
    },
  });
}

// ==================== TAB 3: ACCOUNTS & LEDGERS ====================

async function loadAccountsTab() {
  try {
    const data = await apiFetch('/api/accounts');
    const accounts = data.accounts || [];

    const assetGrid = document.getElementById('accounts-asset-grid');
    const ccGrid = document.getElementById('accounts-cc-grid');

    if (assetGrid) assetGrid.innerHTML = '';
    if (ccGrid) ccGrid.innerHTML = '';

    accounts.forEach((acc) => {
      const isCC = acc.type === 'credit_card';

      if (isCC && ccGrid) {
        const limit = acc.credit_limit || 0;
        const dues = acc.balance || 0;
        const available = acc.available_credit !== undefined ? acc.available_credit : limit - dues;
        const usedPercent = limit > 0 ? Math.min(Math.round((dues / limit) * 100), 100) : 0;

        ccGrid.innerHTML += `
          <div onclick="openLedgerModal(${acc.id}, '${acc.name}')" class="card p-4 sm:p-5 cursor-pointer hover:border-brand-500/50 transition group space-y-3">
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-2.5 min-w-0 pr-2">
                <div class="w-8 h-8 sm:w-9 sm:h-9 rounded-xl bg-rose-500/10 text-rose-500 flex items-center justify-center flex-shrink-0">
                  <i data-lucide="credit-card" class="w-4 h-4 sm:w-5 sm:h-5"></i>
                </div>
                <div class="min-w-0">
                  <h4 class="font-bold text-xs sm:text-sm text-slate-800 dark:text-slate-100 group-hover:text-brand-500 transition truncate">${acc.name}</h4>
                  <span class="text-[10px] sm:text-[11px] text-slate-400 block truncate">${acc.bank_name || 'Credit Card'}${acc.last_four ? ' ••• ' + acc.last_four : ''}${acc.is_primary ? ' • Primary ⭐' : ''}</span>
                </div>
              </div>
              <i data-lucide="chevron-right" class="w-4 h-4 text-slate-400 group-hover:translate-x-0.5 transition flex-shrink-0"></i>
            </div>

            <div class="pt-1">
              <div class="flex items-baseline justify-between">
                <span class="text-xs text-slate-400">Outstanding Dues</span>
                <span class="font-mono font-bold text-sm sm:text-base text-rose-500">${formatINR(dues)}</span>
              </div>
              <div class="w-full bg-slate-200 dark:bg-slate-700 h-2 rounded-full overflow-hidden mt-1.5">
                <div class="bg-rose-500 h-full rounded-full transition-all duration-500" style="width: ${usedPercent}%"></div>
              </div>
              <div class="flex justify-between text-[10px] sm:text-[11px] text-slate-400 mt-1.5">
                <span>Available: <strong class="text-emerald-600 dark:text-emerald-400">${formatINR(available)}</strong></span>
                <span>Limit: ${formatINR(limit)}</span>
              </div>
            </div>
          </div>
        `;
      } else if (assetGrid) {
        assetGrid.innerHTML += `
          <div onclick="openLedgerModal(${acc.id}, '${acc.name}')" class="card p-4 sm:p-5 cursor-pointer hover:border-brand-500/50 transition group space-y-3">
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-2.5 min-w-0 pr-2">
                <div class="w-8 h-8 sm:w-9 sm:h-9 rounded-xl bg-emerald-500/10 text-emerald-500 flex items-center justify-center flex-shrink-0">
                  <i data-lucide="${acc.type === 'cash' ? 'banknote' : 'landmark'}" class="w-4 h-4 sm:w-5 sm:h-5"></i>
                </div>
                <div class="min-w-0">
                  <h4 class="font-bold text-xs sm:text-sm text-slate-800 dark:text-slate-100 group-hover:text-brand-500 transition truncate">${acc.name}</h4>
                  <span class="text-[10px] sm:text-[11px] text-slate-400 capitalize block truncate">${acc.type.replace('_', ' ')}${acc.last_four ? ' ••• ' + acc.last_four : ''}${acc.is_primary ? ' • Primary ⭐' : ''}</span>
                </div>
              </div>
              <i data-lucide="chevron-right" class="w-4 h-4 text-slate-400 group-hover:translate-x-0.5 transition flex-shrink-0"></i>
            </div>

            <div class="pt-1 flex items-baseline justify-between">
              <span class="text-xs text-slate-400">Available Balance</span>
              <span class="font-mono font-bold text-base sm:text-xl text-emerald-600 dark:text-emerald-400">${formatINR(acc.balance)}</span>
            </div>
          </div>
        `;
      }
    });

    if (window.lucide) lucide.createIcons();
  } catch (err) {
    console.error('Accounts tab error:', err);
  }
}

async function openLedgerModal(accountId, accountName) {
  const modal = document.getElementById('modal-ledger');
  if (!modal) return;
  document.getElementById('modal-ledger-title').textContent = `${accountName} Ledger`;
  document.getElementById('modal-ledger-subtitle').textContent = 'Chronological running balance';

  const tbody = document.getElementById('modal-ledger-body');
  const mobileList = document.getElementById('modal-ledger-mobile-list');

  if (tbody) tbody.innerHTML = '<tr><td colspan="4" class="p-4 text-center text-slate-400">Loading ledger...</td></tr>';
  if (mobileList) mobileList.innerHTML = '<p class="p-4 text-center text-xs text-slate-400">Loading ledger...</p>';

  modal.classList.remove('hidden');
  modal.classList.add('flex');

  try {
    const data = await apiFetch(`/api/accounts/${accountId}/ledger?limit=100`);
    const ledger = data.ledger || [];

    const elCount = document.getElementById('modal-ledger-count');
    if (elCount) elCount.textContent = `${ledger.length} transactions`;

    if (ledger.length === 0) {
      if (tbody) tbody.innerHTML = '<tr><td colspan="4" class="p-4 text-center text-slate-400">No transactions recorded.</td></tr>';
      if (mobileList) mobileList.innerHTML = '<p class="p-4 text-center text-xs text-slate-400">No transactions recorded.</p>';
      return;
    }

    if (tbody) tbody.innerHTML = '';
    if (mobileList) mobileList.innerHTML = '';

    ledger.slice().reverse().forEach((item) => {
      const isExpense = item.type === 'expense';
      const isIncome = item.type === 'income';
      const amountPrefix = isExpense ? '-' : isIncome ? '+' : '';
      const amountColor = isExpense ? 'text-rose-500' : isIncome ? 'text-emerald-500' : 'text-blue-500';

      // Desktop table row
      if (tbody) {
        tbody.innerHTML += `
          <tr class="hover:bg-slate-50/50 dark:hover:bg-dark-hover/50 transition">
            <td class="py-2.5 px-4 text-slate-400 text-xs">${item.date}</td>
            <td class="py-2.5 px-4 font-sans text-xs font-medium text-slate-800 dark:text-slate-200">
              ${item.description}
              <span class="text-[10px] text-slate-400 block">${item.category}</span>
            </td>
            <td class="py-2.5 px-4 text-right text-xs font-bold ${amountColor}">${amountPrefix}${formatINR(item.amount)}</td>
            <td class="py-2.5 px-4 text-right text-xs font-bold text-slate-900 dark:text-slate-100">${formatINR(item.balance_after)}</td>
          </tr>
        `;
      }

      // Mobile stacked card (Zero horizontal scroll)
      if (mobileList) {
        mobileList.innerHTML += `
          <div class="p-2.5 space-y-1">
            <div class="flex items-center justify-between">
              <span class="font-semibold text-xs text-slate-800 dark:text-slate-100 truncate pr-2">${item.description}</span>
              <span class="font-mono text-xs font-bold ${amountColor} flex-shrink-0">${amountPrefix}${formatINR(item.amount)}</span>
            </div>
            <div class="flex items-center justify-between text-[10px] text-slate-400">
              <span>${item.date} • ${item.category}</span>
              <span class="font-mono text-slate-700 dark:text-slate-300">Balance: <strong class="text-slate-900 dark:text-white">${formatINR(item.balance_after)}</strong></span>
            </div>
          </div>
        `;
      }
    });
  } catch (err) {
    console.error('Ledger error:', err);
    if (tbody) tbody.innerHTML = '<tr><td colspan="4" class="p-4 text-center text-rose-500">Failed to load ledger.</td></tr>';
    if (mobileList) mobileList.innerHTML = '<p class="p-4 text-center text-xs text-rose-500">Failed to load ledger.</p>';
  }
}

function closeLedgerModal() {
  const modal = document.getElementById('modal-ledger');
  if (modal) {
    modal.classList.add('hidden');
    modal.classList.remove('flex');
  }
}

// ==================== TAB 4: TRANSACTIONS EXPLORER ====================

function initTxFilters() {
  const searchInput = document.getElementById('tx-search');
  const accSelect = document.getElementById('tx-filter-account');
  const catSelect = document.getElementById('tx-filter-category');
  const typeSelect = document.getElementById('tx-filter-type');

  let debounceTimer;
  if (searchInput) {
    searchInput.addEventListener('input', () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        txOffset = 0;
        loadTransactionsTab();
      }, 300);
    });
  }

  const onFilter = () => {
    txOffset = 0;
    loadTransactionsTab();
  };

  if (accSelect) accSelect.addEventListener('change', onFilter);
  if (catSelect) catSelect.addEventListener('change', onFilter);
  if (typeSelect) typeSelect.addEventListener('change', onFilter);

  const btnPrev = document.getElementById('tx-btn-prev');
  if (btnPrev) {
    btnPrev.addEventListener('click', () => {
      if (txOffset >= txLimit) {
        txOffset -= txLimit;
        loadTransactionsTab();
      }
    });
  }

  const btnNext = document.getElementById('tx-btn-next');
  if (btnNext) {
    btnNext.addEventListener('click', () => {
      txOffset += txLimit;
      loadTransactionsTab();
    });
  }
}

async function loadTransactionsTab() {
  const searchEl = document.getElementById('tx-search');
  const accEl = document.getElementById('tx-filter-account');
  const catEl = document.getElementById('tx-filter-category');
  const typeEl = document.getElementById('tx-filter-type');

  const search = searchEl ? searchEl.value : '';
  const accountId = accEl ? accEl.value : '';
  const categoryId = catEl ? catEl.value : '';
  const type = typeEl ? typeEl.value : '';

  const params = new URLSearchParams({
    limit: txLimit,
    offset: txOffset,
  });
  if (search) params.append('search', search);
  if (accountId) params.append('account_id', accountId);
  if (categoryId) params.append('category_id', categoryId);
  if (type) params.append('type', type);
  if (txSelectedTag) params.append('tag', txSelectedTag);

  try {
    const data = await apiFetch(`/api/transactions?${params.toString()}`);
    const txs = data.transactions || [];
    const total = data.total_count || 0;

    const tbody = document.getElementById('tx-table-body');
    const mobileList = document.getElementById('tx-mobile-list');

    if (tbody) tbody.innerHTML = '';
    if (mobileList) mobileList.innerHTML = '';

    if (txs.length === 0) {
      if (tbody) tbody.innerHTML = '<tr><td colspan="5" class="p-6 text-center text-slate-400">No transactions match your filters.</td></tr>';
      if (mobileList) mobileList.innerHTML = '<p class="p-6 text-center text-xs text-slate-400">No transactions match your filters.</p>';
    } else {
      txs.forEach((tx) => {
        const isExpense = tx.type === 'expense';
        const isIncome = tx.type === 'income';
        const amountPrefix = isExpense ? '-' : isIncome ? '+' : '';
        const amountColor = isExpense ? 'text-rose-500' : isIncome ? 'text-emerald-500' : 'text-blue-500';

        const tagBadges = tx.tags && tx.tags.length ? `<div class="flex flex-wrap gap-1 mt-1">${tx.tags.map((t) => `<button onclick="filterByTag('${t}')" class="px-1.5 py-0.2 rounded bg-slate-200 dark:bg-slate-700 text-[9px] text-slate-600 dark:text-slate-300 hover:bg-slate-300">#${t}</button>`).join('')}</div>` : '';

        // 1. Desktop Table Row
        if (tbody) {
          tbody.innerHTML += `
            <tr class="hover:bg-slate-50/50 dark:hover:bg-dark-hover/50 transition">
              <td class="py-3 px-4 font-mono text-xs text-slate-400">${tx.date}</td>
              <td class="py-3 px-4 font-semibold text-slate-800 dark:text-slate-100">
                ${tx.description}
                ${tagBadges}
              </td>
              <td class="py-3 px-4 text-slate-600 dark:text-slate-300">${tx.category_name || (tx.type === 'transfer' ? 'Transfer' : 'Uncategorized')}</td>
              <td class="py-3 px-4 text-slate-500 dark:text-slate-400">${tx.account_name || ''}</td>
              <td class="py-3 px-4 text-right font-mono font-bold ${amountColor}">${amountPrefix}${formatINR(tx.amount)}</td>
            </tr>
          `;
        }

        // 2. Mobile Stacked Card (Zero horizontal scroll!)
        if (mobileList) {
          mobileList.innerHTML += `
            <div class="p-3.5 space-y-1.5">
              <div class="flex items-center justify-between gap-2">
                <span class="font-semibold text-xs sm:text-sm text-slate-800 dark:text-slate-100 truncate">${tx.description}</span>
                <span class="font-mono text-xs sm:text-sm font-bold ${amountColor} flex-shrink-0">${amountPrefix}${formatINR(tx.amount)}</span>
              </div>
              <div class="flex flex-wrap items-center gap-1.5 text-[10px] sm:text-[11px] text-slate-400">
                <span class="font-mono">${tx.date}</span>
                <span>•</span>
                <span class="text-slate-600 dark:text-slate-300 font-medium">${tx.category_name || (tx.type === 'transfer' ? 'Transfer' : 'Uncategorized')}</span>
                <span>•</span>
                <span class="text-slate-500">${tx.account_name || ''}</span>
              </div>
              ${tagBadges}
            </div>
          `;
        }
      });
    }

    // Pagination controls
    const elPagInfo = document.getElementById('tx-pagination-info');
    if (elPagInfo) elPagInfo.textContent = `Showing ${txs.length > 0 ? txOffset + 1 : 0}–${Math.min(txOffset + txs.length, total)} of ${total}`;
    const btnPrev = document.getElementById('tx-btn-prev');
    if (btnPrev) btnPrev.disabled = txOffset === 0;
    const btnNext = document.getElementById('tx-btn-next');
    if (btnNext) btnNext.disabled = !data.has_more;
  } catch (err) {
    console.error('Tx table error:', err);
  }
}

// ==================== TAB 5: RECURRING & BILLS ====================

function initRecurringFilters() {
  const btnAll = document.getElementById('rec-filter-all');
  const btnActive = document.getElementById('rec-filter-active');

  if (btnAll && btnActive) {
    btnAll.addEventListener('click', () => {
      recurringFilter = 'all';
      btnAll.className = 'px-2 py-0.5 rounded text-xs font-semibold bg-brand-500 text-white';
      btnActive.className = 'px-2 py-0.5 rounded text-xs font-semibold text-slate-400 hover:text-slate-200';
      loadRecurringTab();
    });

    btnActive.addEventListener('click', () => {
      recurringFilter = 'active';
      btnActive.className = 'px-2 py-0.5 rounded text-xs font-semibold bg-brand-500 text-white';
      btnAll.className = 'px-2 py-0.5 rounded text-xs font-semibold text-slate-400 hover:text-slate-200';
      loadRecurringTab();
    });
  }
}

async function loadRecurringTab() {
  try {
    const data = await apiFetch('/api/recurring');
    const recurringList = data.recurring || [];
    const upcomingList = data.upcoming || [];

    // 1. KPI Cards
    const elCost = document.getElementById('rec-monthly-cost');
    if (elCost) elCost.textContent = `${formatINR(data.monthly_burn)}/mo`;

    const activeCount = recurringList.filter((r) => r.is_active).length;
    const elActive = document.getElementById('rec-active-count');
    if (elActive) elActive.textContent = activeCount;

    const elUpCount = document.getElementById('rec-upcoming-count');
    if (elUpCount) elUpCount.textContent = upcomingList.length;

    // 2. Render Upcoming List
    const upContainer = document.getElementById('recurring-upcoming-list');
    if (upContainer) {
      upContainer.innerHTML = '';
      if (upcomingList.length === 0) {
        upContainer.innerHTML = '<p class="text-xs text-slate-400 p-4 text-center">No bills due in the next 30 days.</p>';
      } else {
        upcomingList.forEach((item) => {
          const days = item.days_until_due;
          let badgeText = `Due in ${days} days`;
          let badgeClass = 'bg-slate-200 dark:bg-slate-700 text-slate-600 dark:text-slate-300';

          if (days === 0) {
            badgeText = 'Due Today!';
            badgeClass = 'bg-rose-500/10 text-rose-500 border border-rose-500/20 font-bold';
          } else if (days === 1) {
            badgeText = 'Due Tomorrow';
            badgeClass = 'bg-amber-500/10 text-amber-500 border border-amber-500/20 font-bold';
          } else if (days < 0) {
            badgeText = `${Math.abs(days)}d Overdue`;
            badgeClass = 'bg-rose-500 text-white font-bold';
          } else if (days <= 5) {
            badgeClass = 'bg-amber-500/10 text-amber-500 border border-amber-500/20';
          }

          upContainer.innerHTML += `
            <div class="p-3 rounded-xl bg-slate-50 dark:bg-dark-bg/60 border border-slate-100 dark:border-dark-border flex items-center justify-between gap-2">
              <div class="flex items-center gap-2.5 min-w-0">
                <div class="w-8 h-8 rounded-lg bg-amber-500/10 text-amber-500 flex items-center justify-center flex-shrink-0">
                  <i data-lucide="calendar" class="w-4 h-4"></i>
                </div>
                <div class="min-w-0">
                  <span class="font-bold text-xs sm:text-sm text-slate-800 dark:text-slate-100 block truncate">${item.description}</span>
                  <div class="text-[10px] sm:text-[11px] text-slate-400 flex items-center gap-1.5 mt-0.5">
                    <span class="font-mono">${item.next_due}</span>
                    <span>•</span>
                    <span class="truncate">${item.account_name || 'Account not set'}</span>
                  </div>
                </div>
              </div>
              <div class="text-right flex-shrink-0">
                <span class="font-mono font-bold text-xs sm:text-sm text-slate-900 dark:text-slate-100 block">${formatINR(item.amount)}</span>
                <span class="px-2 py-0.5 rounded text-[9px] sm:text-[10px] inline-block mt-0.5 ${badgeClass}">${badgeText}</span>
              </div>
            </div>
          `;
        });
      }
    }

    // 3. Render All Recurring List
    const allContainer = document.getElementById('recurring-all-list');
    if (allContainer) {
      allContainer.innerHTML = '';
      const filtered = recurringFilter === 'active' ? recurringList.filter((r) => r.is_active) : recurringList;

      if (filtered.length === 0) {
        allContainer.innerHTML = `
          <div class="card p-6 text-center text-slate-400 space-y-1.5">
            <i data-lucide="repeat" class="w-6 h-6 mx-auto text-slate-500"></i>
            <p class="font-medium text-xs">No recurring subscriptions recorded.</p>
            <p class="text-[11px]">Add subscriptions via Telegram anytime (e.g., <em>"Add Netflix ₹649 monthly subscription"</em>).</p>
          </div>
        `;
      } else {
        filtered.forEach((r) => {
          const isAct = r.is_active;
          allContainer.innerHTML += `
            <div class="p-3 sm:p-4 rounded-xl bg-slate-50 dark:bg-dark-bg/60 border border-slate-100 dark:border-dark-border flex items-center justify-between gap-3 ${!isAct ? 'opacity-60' : ''}">
              <div class="flex items-center gap-3 min-w-0">
                <div class="w-8 h-8 sm:w-9 sm:h-9 rounded-xl ${isAct ? 'bg-brand-500/10 text-brand-500' : 'bg-slate-200 dark:bg-slate-700 text-slate-400'} flex items-center justify-center flex-shrink-0">
                  <i data-lucide="repeat" class="w-4 h-4"></i>
                </div>
                <div class="min-w-0">
                  <div class="flex items-center gap-2">
                    <span class="font-bold text-xs sm:text-sm text-slate-800 dark:text-slate-100 truncate">${r.description}</span>
                    ${r.auto_log ? '<span class="px-1.5 py-0.2 rounded bg-blue-500/10 text-blue-500 text-[9px] font-bold">Auto-Log</span>' : ''}
                    ${!isAct ? '<span class="px-1.5 py-0.2 rounded bg-slate-500/10 text-slate-400 text-[9px] font-bold">Paused</span>' : ''}
                  </div>
                  <div class="text-[10px] sm:text-[11px] text-slate-400 flex flex-wrap items-center gap-1.5 mt-0.5">
                    <span class="capitalize font-medium text-slate-600 dark:text-slate-300">${r.frequency}</span>
                    <span>•</span>
                    <span>Next: <strong class="font-mono text-slate-700 dark:text-slate-300">${r.next_due}</strong></span>
                    <span>•</span>
                    <span class="truncate">${r.category_name || 'General'}</span>
                  </div>
                </div>
              </div>
              <div class="text-right flex-shrink-0">
                <span class="font-mono font-bold text-xs sm:text-sm text-slate-900 dark:text-slate-100">${formatINR(r.amount)}</span>
                <span class="text-[10px] text-slate-400 block capitalize">/${r.frequency === 'custom' ? r.frequency_days + 'd' : r.frequency}</span>
              </div>
            </div>
          `;
        });
      }
    }

    if (window.lucide) lucide.createIcons();
  } catch (err) {
    console.error('Recurring tab error:', err);
  }
}

// ==================== TAB 6: BUDGETS ====================

async function loadBudgetsTab() {
  try {
    const data = await apiFetch(`/api/budgets?month=${currentMonth}&year=${currentYear}`);
    const budgets = data.budgets || [];

    const container = document.getElementById('budgets-grid');
    if (!container) return;
    container.innerHTML = '';

    if (budgets.length === 0) {
      container.innerHTML = `
        <div class="col-span-full card p-8 text-center text-slate-400 space-y-2">
          <i data-lucide="target" class="w-8 h-8 mx-auto text-slate-500"></i>
          <p class="font-medium">No budgets set for this period.</p>
          <p class="text-xs">Set a budget anytime via Telegram (e.g. <em>"Set a ₹8,000 Food budget"</em>).</p>
        </div>
      `;
      if (window.lucide) lucide.createIcons();
      return;
    }

    budgets.forEach((b) => {
      const isOver = b.status === 'exceeded';
      const isWarn = b.status === 'warning';
      const statusColor = isOver ? 'text-rose-500' : isWarn ? 'text-amber-500' : 'text-emerald-500';
      const statusBg = isOver ? 'bg-rose-500' : isWarn ? 'bg-amber-500' : 'bg-emerald-500';

      container.innerHTML += `
        <div class="card p-4 sm:p-5 space-y-3">
          <div class="flex items-center justify-between">
            <h4 class="font-bold text-xs sm:text-sm text-slate-800 dark:text-slate-100 truncate pr-2">${b.category_name}</h4>
            <span class="px-2 py-0.5 rounded text-[10px] sm:text-[11px] font-bold uppercase flex-shrink-0 ${isOver ? 'bg-rose-500/10 text-rose-500' : isWarn ? 'bg-amber-500/10 text-amber-500' : 'bg-emerald-500/10 text-emerald-500'}">
              ${b.status.replace('_', ' ')}
            </span>
          </div>

          <div class="flex items-baseline justify-between pt-1">
            <span class="text-xs text-slate-400">Spent: <strong class="text-slate-800 dark:text-slate-100">${formatINR(b.spent)}</strong></span>
            <span class="font-mono text-xs text-slate-400">Limit: ${formatINR(b.monthly_limit)}</span>
          </div>

          <div class="w-full bg-slate-200 dark:bg-slate-700 h-2 rounded-full overflow-hidden">
            <div class="${statusBg} h-full rounded-full transition-all duration-500" style="width: ${Math.min(b.percentage, 100)}%"></div>
          </div>

          <div class="flex items-center justify-between text-xs pt-1 border-t border-slate-100 dark:border-dark-border text-slate-500 dark:text-slate-400">
            <span>Remaining: <strong class="${statusColor}">${formatINR(b.remaining)}</strong></span>
            <span>${b.days_remaining}d (${formatINR(b.daily_remaining)}/d)</span>
          </div>
        </div>
      `;
    });

    if (window.lucide) lucide.createIcons();
  } catch (err) {
    console.error('Budgets tab error:', err);
  }
}

// ==================== TAB 7: DEBTS & SPLITS ====================

async function loadDebtsTab() {
  try {
    const data = await apiFetch('/api/debts');

    const elOwed = document.getElementById('debt-total-owed');
    if (elOwed) elOwed.textContent = formatINR(data.total_owed_to_you || 0);
    const elOwe = document.getElementById('debt-total-owe');
    if (elOwe) elOwe.textContent = formatINR(data.total_you_owe || 0);

    const list = document.getElementById('debts-people-list');
    if (!list) return;
    list.innerHTML = '';
    const debts = data.debts || [];

    if (debts.length === 0) {
      list.innerHTML = '<p class="text-xs text-slate-400 p-4 text-center">No active debts or split records.</p>';
      return;
    }

    debts.forEach((p) => {
      const net = p.net_amount || 0;
      const isOwed = net > 0;
      const isEven = net === 0;

      list.innerHTML += `
        <div onclick="openDebtModal(${p.id}, '${p.name}')" class="flex items-center justify-between py-2.5 px-2 rounded-lg hover:bg-slate-50 dark:hover:bg-dark-hover/60 cursor-pointer transition gap-2">
          <div class="flex items-center gap-2.5 min-w-0">
            <div class="w-7 h-7 sm:w-8 sm:h-8 rounded-full bg-slate-200 dark:bg-slate-700 font-bold text-xs flex items-center justify-center text-slate-700 dark:text-slate-200 flex-shrink-0">
              ${p.name.charAt(0)}
            </div>
            <div class="min-w-0">
              <h5 class="font-bold text-xs sm:text-sm text-slate-800 dark:text-slate-100 truncate">${p.name}</h5>
              <span class="text-[10px] sm:text-[11px] text-slate-400 block">${p.transaction_count} records</span>
            </div>
          </div>
          <div class="text-right flex-shrink-0">
            <div class="font-mono text-xs sm:text-sm font-bold ${isOwed ? 'text-emerald-500' : isEven ? 'text-slate-400' : 'text-rose-500'}">
              ${isOwed ? '+' : ''}${formatINR(net)}
            </div>
            <span class="text-[9px] sm:text-[10px] text-slate-400 block">${isOwed ? 'owes you' : isEven ? 'settled' : 'you owe'}</span>
          </div>
        </div>
      `;
    });
  } catch (err) {
    console.error('Debts tab error:', err);
  }
}

async function openDebtModal(personId, personName) {
  const modal = document.getElementById('modal-debt');
  if (!modal) return;
  document.getElementById('modal-debt-title').textContent = `${personName} — Debt Ledger`;

  const container = document.getElementById('modal-debt-body');
  if (container) container.innerHTML = '<p class="text-center text-xs text-slate-400">Loading history...</p>';

  modal.classList.remove('hidden');
  modal.classList.add('flex');

  try {
    const data = await apiFetch(`/api/debts/${personId}`);
    const history = data.history || [];

    const elSub = document.getElementById('modal-debt-subtitle');
    if (elSub) elSub.textContent = `Net Balance: ${formatINR(data.net_balance)}`;

    if (history.length === 0) {
      if (container) container.innerHTML = '<p class="text-center text-xs text-slate-400">No records found with this person.</p>';
      return;
    }

    if (container) {
      container.innerHTML = '';
      history.forEach((h) => {
        const isCredit = h.amount > 0;
        container.innerHTML += `
          <div class="p-2.5 sm:p-3 rounded-xl bg-slate-50 dark:bg-dark-bg/60 border border-slate-100 dark:border-dark-border flex justify-between items-center text-xs gap-2">
            <div class="min-w-0">
              <div class="font-semibold text-slate-800 dark:text-slate-100 truncate">${h.description}</div>
              <span class="text-[10px] text-slate-400 block">${h.date} • Type: ${h.type}</span>
            </div>
            <div class="font-mono font-bold ${isCredit ? 'text-emerald-500' : 'text-rose-500'} flex-shrink-0">
              ${isCredit ? '+' : ''}${formatINR(h.amount)}
            </div>
          </div>
        `;
      });
    }
  } catch (err) {
    console.error('Debt modal error:', err);
    if (container) container.innerHTML = '<p class="text-center text-xs text-rose-500">Failed to load debt history.</p>';
  }
}

function initModals() {
  const closeLedgerBtn = document.getElementById('modal-ledger-close');
  if (closeLedgerBtn) closeLedgerBtn.addEventListener('click', closeLedgerModal);

  const closeDebtBtn = document.getElementById('modal-debt-close');
  if (closeDebtBtn) {
    closeDebtBtn.addEventListener('click', () => {
      const modal = document.getElementById('modal-debt');
      if (modal) {
        modal.classList.add('hidden');
        modal.classList.remove('flex');
      }
    });
  }
}
