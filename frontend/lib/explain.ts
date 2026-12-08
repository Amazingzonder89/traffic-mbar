import type { Lang } from "./types";

/**
 * «Как это читать» for every report block: what it shows, how the numbers are put together, and which sources feed it.
 * `sources` = source kinds/ids from the report's `sources` list; the panel shows links for the ones connected.
 */
export type BlockId = "forecast" | "bridge" | "drivers" | "advice" | "markets" | "history" | "season" | "byMarket" | "flights" | "events" | "kpis" | "sources";

interface Ex { what: string; how: string[]; read?: string; sources: string[] }

export const EXPLAIN: Record<Lang, Record<BlockId, Ex>> = {
  ru: {
    kpis: {
      what: "Четыре быстрых ориентира: как шёл поток последний месяц, насколько сейчас сезон, что с авиатрафиком и сколько было заметных событий.",
      how: [
        "Последние 30 дней — сумма прибытий за 30 дней до вчера, сравнение с теми же днями год назад.",
        "Сезонный индекс — насколько текущий месяц больше или меньше среднего месяца года (1,00 = обычный). Годы 2020–2022 не учитываются.",
        "Прилёты за 7 дней — число рейсов в аэропорт к той же неделе год назад (если аэропорт подключён).",
        "Значимые события — новости за 30 дней с силой влияния не меньше 0,3 по модулю.",
      ],
      sources: ["stats", "flights", "news"],
    },
    forecast: {
      what: "Сколько людей приедет в город по дням: слева — факт, справа — прогноз и коридор, в котором поток окажется с вероятностью 80%.",
      how: [
        "Месячная официальная статистика (провинция или Cục Thống kê) раскладывается по дням: по реальным прилётам, если они есть, иначе по типичному профилю дней недели.",
        "Работают две модели: Prophet (тренд, сезонность, праздники Вьетнама и стран гостей) и сезонная модель «как год назад × текущий рост». Их веса подбираются по тому, какая точнее угадывала прошлое (проверка на истории).",
        "Ширина коридора не задана вручную: она подобрана так, чтобы в прошлых проверках 80% фактов попадали внутрь.",
        "Поверх базового прогноза добавляется поправка по странам-источникам (погода у них дома, интерес к городу, курс валют, тон новостей). Поправка ограничена ±15% на страну.",
      ],
      read: "Смотрите на коридор, а не на одну линию: если планируете закупки — ориентируйтесь на нижнюю границу, персонал на пиковые дни — на верхнюю.",
      sources: ["stats", "flights", "holidays", "signals"],
    },
    bridge: {
      what: "Из чего складывается итоговое число: от обычного уровня для этих дат к прогнозу.",
      how: [
        "Обычный уровень — среднее за те же даты в трёх последних нормальных годах (2020–2022 исключены из-за ковида).",
        "Тренд и календарь — насколько модель поднимает или опускает обычный уровень с учётом роста рынка, сезона и праздников.",
        "Сигналы стран — поправка по странам гостей: погода, интерес к направлению, валюта, новости.",
        "Отметка «год назад» — сколько приехало в те же даты прошлого года, для сверки.",
      ],
      sources: ["stats", "signals"],
    },
    drivers: {
      what: "Отдельные причины, которые сдвигают прогноз вверх или вниз, и их вклад в процентах.",
      how: [
        "Календарь и тренд: вклад сезона, праздников и многолетнего роста из модели Prophet относительно её базовой линии.",
        "Сигналы: для каждой страны отклонение сигнала от его обычного значения умножается на чувствительность, которую модель нашла на истории.",
        "Полоса вправо — добавляет гостей, влево — убирает. Длина полосы — относительная сила.",
      ],
      sources: ["stats", "signals", "holidays"],
    },
    advice: {
      what: "Практические выводы для кафе, бара, ресторана или отеля.",
      how: [
        "Текст собран по шаблонам из уже посчитанных чисел прогноза; новых чисел в нём нет.",
        "Советы зависят от направления прогноза (рост больше 3% к прошлому году, спад больше 3% или ровно), ближайших праздников, крупнейшего зарубежного рынка, погодных рисков и ожиданий по странам.",
      ],
      sources: [],
    },
    markets: {
      what: "Откуда едут иностранные гости и чего ждать от каждой страны в выбранный период.",
      how: [
        "Доля страны — из официальной статистики прибытий по странам (если её нет — из прилётов или средней по Вьетнаму).",
        "Для каждой страны собираются сигналы: просмотры статьи о городе в Википедии на языке страны, погода дома против нормы, курс валюты к донгу, тон новостей о Вьетнаме, праздники дома, события.",
        "Чувствительность к каждому сигналу оценивается регрессией на истории и «притягивается» к разумным заранее заданным значениям, пока данных мало.",
        "Ожидание по стране ограничено ±15%. Вклад в город = доля иностранцев × доля страны × ожидание.",
      ],
      read: "Минус у страны — не катастрофа, а повод сместить рекламу и меню в сторону растущих рынков.",
      sources: ["signals", "stats", "news"],
    },
    history: {
      what: "Все прибытия с 2019 года: по месяцам, по годам или с наложением лет друг на друга.",
      how: [
        "Каждый месяц берётся из лучшего доступного источника: официальные данные важнее загруженных, загруженные важнее демо. Двойного счёта нет.",
        "Штриховка — месяц пока заполнен демо-данными (реальная статистика ещё не загружена). Светлый цвет — оценка, а не опубликованная цифра.",
        "Изменение за период сравнивается с таким же по длине предыдущим периодом; «к 2019» — с доковидным уровнем.",
      ],
      read: "Наложение лет удобно, чтобы увидеть, раньше или позже обычного начинается сезон.",
      sources: ["stats"],
    },
    season: {
      what: "Карта «месяц × год»: где поток был выше или ниже обычного.",
      how: [
        "Цвет — объём прибытий за месяц.",
        "В подсказке — отклонение от нормы этого месяца: среднего за все годы, кроме 2020–2022.",
      ],
      sources: ["stats"],
    },
    byMarket: {
      what: "Сколько гостей приезжает из каждой страны по годам.",
      how: [
        "Месячные прибытия по странам из Cục Thống kê, сложенные в годы. Неполный год подписан числом месяцев.",
        "Годы, где пока только демо-данные, отмечены штриховкой.",
      ],
      sources: ["stats"],
    },
    flights: {
      what: "Сколько рейсов прилетает в аэропорт и из каких стран.",
      how: ["Прилёты по дням из AeroDataBox (бесплатный тариф, если подключён). Страна — по аэропорту вылета."],
      sources: ["flights"],
    },
    events: {
      what: "Новости, которые влияют на поток: визы, рейсы, фестивали, погода, экономика, политика.",
      how: [
        "Новости читаются из RSS туристических разделов СМИ каждые 30 минут.",
        "Правила относят новость к типу, стране и городу и ставят силу влияния от −1 до +1.",
        "Влияние со временем затухает (обычно наполовину за 14 дней), поэтому старые новости почти не двигают прогноз.",
        "Ссылка ведёт на оригинал публикации.",
      ],
      sources: ["news"],
    },
    sources: {
      what: "Все источники, из которых собран этот отчёт, со ссылками и временем последнего обновления.",
      how: ["Сбор идёт автоматически по расписанию. Если источник не ответил, отчёт показывает последние успешные данные и помечает источник."],
      sources: [],
    },
  },
  en: {
    kpis: {
      what: "Four quick markers: how the last month went, how strong the season is, air traffic and notable events.",
      how: [
        "Last 30 days — arrivals over the 30 days to yesterday vs the same days a year ago.",
        "Seasonal index — how this month compares with an average month (1.00 = typical). 2020–2022 excluded.",
        "Arrivals in 7 days — flights into the airport vs the same week a year ago (if the airport is connected).",
        "Notable events — news in the last 30 days with |impact| ≥ 0.3.",
      ],
      sources: ["stats", "flights", "news"],
    },
    forecast: {
      what: "How many people arrive per day: actuals on the left, forecast and the 80% range on the right.",
      how: [
        "Monthly official statistics (province or General Statistics Office) are spread over days using real flights where available, otherwise a typical weekday profile.",
        "Two models run: Prophet (trend, seasonality, holidays in Vietnam and source countries) and a seasonal model «same period last year × current growth». Their weights come from which one predicted the past better (backtest).",
        "The band width is not set by hand: it is tuned so that 80% of past actuals fell inside it.",
        "A source-market adjustment is applied on top (home weather, destination interest, FX, news tone), capped at ±15% per country.",
      ],
      read: "Plan on the band, not the line: stock purchases on the lower edge, peak-day staffing on the upper.",
      sources: ["stats", "flights", "holidays", "signals"],
    },
    bridge: {
      what: "How the final number is built: from the usual level for these dates to the forecast.",
      how: [
        "Usual level — mean of the same dates over the last three normal years (2020–2022 excluded).",
        "Trend and calendar — how the model moves the usual level for growth, season and holidays.",
        "Country signals — adjustment from source markets: weather, interest, currency, news.",
        "The «last year» mark shows the same dates last year for reference.",
      ],
      sources: ["stats", "signals"],
    },
    drivers: {
      what: "The individual reasons moving the forecast up or down, and their contribution.",
      how: [
        "Calendar and trend: season, holiday and long-term growth from Prophet relative to its baseline.",
        "Signals: each country's signal deviation times the sensitivity found in history.",
        "Bar to the right adds guests, to the left removes them; length is relative strength.",
      ],
      sources: ["stats", "signals", "holidays"],
    },
    advice: {
      what: "Practical takeaways for a café, bar, restaurant or hotel.",
      how: ["Built from templates using the computed numbers only; no new numbers are introduced.", "Tips depend on the forecast direction (above +3% / below −3% vs last year, or flat), upcoming holidays, the largest foreign market, weather risks and country outlooks."],
      sources: [],
    },
    markets: {
      what: "Where foreign guests come from and what to expect from each country.",
      how: [
        "Country share — official arrivals by nationality (or flights / national average when missing).",
        "Signals per country: Wikipedia pageviews of the city in that language, home weather vs normal, currency vs dong, news tone, home holidays, events.",
        "Sensitivities are fitted on history and pulled towards sensible priors while data is thin.",
        "Each country is capped at ±15%. Contribution to the city = foreign share × country share × outlook.",
      ],
      read: "A negative market is a cue to shift promotion and menu towards growing ones.",
      sources: ["signals", "stats", "news"],
    },
    history: {
      what: "All arrivals since 2019: by month, by year, or with years overlaid.",
      how: [
        "Each month comes from the best available source: official over uploaded over demo; no double counting.",
        "Hatched — the month is still demo data. Light colour — an estimate, not a published figure.",
        "Period change compares with the previous period of the same length; «vs 2019» with the pre-COVID level.",
      ],
      read: "Overlaid years show whether the season starts earlier or later than usual.",
      sources: ["stats"],
    },
    season: {
      what: "Month × year map: where arrivals were above or below usual.",
      how: ["Colour — monthly arrivals.", "Tooltip — deviation from that month's norm (all years except 2020–2022)."],
      sources: ["stats"],
    },
    byMarket: {
      what: "Arrivals from each country by year.",
      how: ["Monthly arrivals by nationality (GSO) summed into years; incomplete years show the month count.", "Years with demo data only are hatched."],
      sources: ["stats"],
    },
    flights: {
      what: "Flights arriving at the airport and their origin countries.",
      how: ["Daily arrivals from AeroDataBox (free tier, if connected). Country by departure airport."],
      sources: ["flights"],
    },
    events: {
      what: "News that moves arrivals: visas, flights, festivals, weather, economy, politics.",
      how: [
        "Travel sections of news outlets are read via RSS every 30 minutes.",
        "Rules assign type, country and city and an impact from −1 to +1.",
        "Impact fades (usually halves in 14 days), so old news barely moves the forecast.",
        "The link opens the original article.",
      ],
      sources: ["news"],
    },
    sources: {
      what: "Every source behind this report, with links and last update time.",
      how: ["Collection runs on a schedule. If a source fails, the report keeps the last good data and flags the source."],
      sources: [],
    },
  },
};

/** New UI strings for the redesigned report (kept apart from the base dictionary). */
export const COPY = {
  ru: {
    howToRead: "Как это читать", whatShows: "Что показывает", howBuilt: "Как складывается", whereFrom: "Откуда данные", tip: "Совет",
    noLinkedSources: "Внешних источников нет — блок считается из данных выше.",
    chapters: { forecast: "Прогноз", why: "Почему так", markets: "Гости по странам", history: "История", events: "События", sources: "Источники" },
    onThisPage: "В отчёте",
    bridgeTitle: "Как получилось это число", bridgeNormal: "Обычный уровень", bridgeModel: "Тренд и календарь", bridgeSignals: "Сигналы стран",
    bridgeResult: "Прогноз", bridgeLY: "год назад",
    bridgeLead: (n: string, ly: string) => `Прогноз ${n}; в те же даты прошлого года было ${ly}.`,
    advice: "Что делать заведению",
    histTitle: "Статистика за длинный период", range: "Период", r1: "12 мес", r3: "3 года", r5: "5 лет", rall: "С 2019",
    metricLbl: "Показатель", mTotal: "Все", mIntl: "Иностранцы", mDom: "Внутренние",
    viewLbl: "Вид", vMonth: "По месяцам", vYear: "По годам", vOverlay: "Годы наложением",
    statSum: "Всего за период", statAvg: "В среднем за месяц", statPeak: "Пиковый месяц", statPrev: "К прошлому такому же периоду", stat2019: "К уровню 2019",
    demoMonths: (n: number) => `демо-данных: ${n} мес.`, estimated: "оценка", official: "официальные", demoLegend: "демо", estimateLegend: "оценка",
    download: "Скачать CSV", byMarketTitle: "Гости по странам, по годам", monthsShort: (n: number) => `${n} мес.`,
    seasonTitle: "Сезонность: месяц × год",
    eventsAll: "Все новости и источники", filterAll: "Все", noEventsType: "Событий такого типа нет.",
    openSource: "Открыть источник", demoNoLink: "демо-пример, без ссылки",
    marketEventsLead: "События, учтённые в прогнозе по странам",
    sourcesTitle: "Источники этого отчёта", updatedAgo: (h: string) => `обновлено ${h}`, notYet: "ещё не обновлялся", failed: "последний запуск с ошибкой",
    srcFreq: "Как часто", srcLicense: "Условия", srcFeeds: "Что питает",
    sourcesPage: "Источники и новости", sourcesLead: "Всё, откуда сервис берёт данные: официальная статистика, сигналы стран, новости. Только бесплатные открытые источники, сбор идёт сам по расписанию.",
    feedsTitle: "Ленты, которые читает сервис", newsArchive: "Архив новостей за 120 дней", searchNews: "Поиск по новостям", allCities: "Все города",
    countryWide: "вся страна", connected: "подключён", notConnected: "не подключён", demoSrc: "демо",
    howItWorks: "Как устроен прогноз", step1: "Собираем", step1b: "Официальная статистика Вьетнама, погода, курсы, интерес к городам и новости — автоматически, из бесплатных открытых источников.",
    step2: "Считаем", step2b: "Две модели предсказывают поток по дням; веса подбираются по тому, какая точнее угадывала прошлое.",
    step3: "Поправляем", step3b: "Сигналы из стран гостей сдвигают прогноз: холодно в Сеуле, дешевле рубль, новые рейсы.",
    step4: "Объясняем", step4b: "У каждого блока есть «Как это читать»: что показано, как посчитано и ссылки на источники.",
    citiesGrid: "Города", seeSources: "Все источники",
  },
  en: {
    howToRead: "How to read this", whatShows: "What it shows", howBuilt: "How it's built", whereFrom: "Where the data comes from", tip: "Tip",
    noLinkedSources: "No external sources — computed from the data above.",
    chapters: { forecast: "Forecast", why: "Why", markets: "Guests by country", history: "History", events: "Events", sources: "Sources" },
    onThisPage: "In this report",
    bridgeTitle: "How this number is built", bridgeNormal: "Usual level", bridgeModel: "Trend & calendar", bridgeSignals: "Country signals",
    bridgeResult: "Forecast", bridgeLY: "last year",
    bridgeLead: (n: string, ly: string) => `Forecast ${n}; the same dates last year had ${ly}.`,
    advice: "What to do",
    histTitle: "Long-period statistics", range: "Period", r1: "12 mo", r3: "3 years", r5: "5 years", rall: "Since 2019",
    metricLbl: "Metric", mTotal: "All", mIntl: "Foreign", mDom: "Domestic",
    viewLbl: "View", vMonth: "Monthly", vYear: "Yearly", vOverlay: "Years overlaid",
    statSum: "Total in period", statAvg: "Average month", statPeak: "Peak month", statPrev: "vs previous same-length period", stat2019: "vs 2019 level",
    demoMonths: (n: number) => `demo data: ${n} mo`, estimated: "estimate", official: "official", demoLegend: "demo", estimateLegend: "estimate",
    download: "Download CSV", byMarketTitle: "Guests by country, by year", monthsShort: (n: number) => `${n} mo`,
    seasonTitle: "Seasonality: month × year",
    eventsAll: "All news and sources", filterAll: "All", noEventsType: "No events of this type.",
    openSource: "Open source", demoNoLink: "demo sample, no link",
    marketEventsLead: "Events used in the country outlook",
    sourcesTitle: "Sources of this report", updatedAgo: (h: string) => `updated ${h}`, notYet: "not updated yet", failed: "last run failed",
    srcFreq: "How often", srcLicense: "Terms", srcFeeds: "Feeds",
    sourcesPage: "Sources and news", sourcesLead: "Everything the service reads: official statistics, source-market signals, news. Free open sources only, collected on a schedule.",
    feedsTitle: "Feeds the service reads", newsArchive: "News archive, last 120 days", searchNews: "Search news", allCities: "All cities",
    countryWide: "whole country", connected: "connected", notConnected: "not connected", demoSrc: "demo",
    howItWorks: "How the forecast works", step1: "Collect", step1b: "Vietnam's official statistics, weather, FX, destination interest and news — automatically, from free open sources.",
    step2: "Model", step2b: "Two models forecast daily arrivals; weights follow which predicted the past better.",
    step3: "Adjust", step3b: "Signals from guests' home countries shift the forecast: cold in Seoul, cheaper rouble, new flights.",
    step4: "Explain", step4b: "Every block has «How to read this»: what it shows, how it's computed, links to sources.",
    citiesGrid: "Cities", seeSources: "All sources",
  },
};
