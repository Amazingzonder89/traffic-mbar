"use client";
import { usePrefs } from "@/lib/prefs";
import { Crumbs } from "../ui/chrome";

const RU = [
  ["Что мы прогнозируем", "Число прибытий туристов в город (международные + внутренние) за 7, 30 и 90 дней. Для страны — международные прибытия. Это не число гостей вашего заведения, а размер «моря», в котором вы ловите гостей."],
  ["Откуда данные", "Месячная статистика — Cục Thống kê (NSO), Cục Du lịch и отчёты провинций (бесплатно). Структура рейсов — страница аэропорта в Википедии; при желании — бесплатный тариф AeroDataBox. События — новости туризма (VnExpress, Tuổi Trẻ, VietnamPlus). Праздники — календарь Вьетнама: Тет, День королей Хунгов, 30/4–1/5, 2/9 и местные фестивали. Источники без подключённого ключа показываются как «Демо-данные»: это синтетика для проверки интерфейса, а не статистика."],
  ["Как получается дневной ряд", "Статистика публикуется помесячно. Мы раскладываем месяц по дням пропорционально прилётам (или по профилю дней недели, если авиаданных нет). Текущий месяц, ещё не опубликованный статистикой, оцениваем по прилётам и помечаем как «оценка»."],
  ["Модель", "Ансамбль из двух моделей: Prophet (годовая и недельная сезонность, праздники Вьетнама) и «сезонный наивный с ростом» (те же дни год назад × текущий темп роста). Веса — по ошибке на истории для каждого горизонта. Период COVID (февраль 2020 — декабрь 2022) исключён из обучения — иначе модель «запомнит» обвал. Прогноз пересчитывается раз в сутки; при открытии отчёта ничего не считается заново."],
  ["Сигналы стран-источников", "Поверх базового прогноза работает поправка по каждой стране, откуда едут туристы: интерес к направлению — просмотры статьи о городе в Википедии на языке страны (бесплатный и открытый аналог поисковых трендов, опережает поездки на недели); погода дома (холоднее нормы — больше желающих на пляж); курс валюты к донгу; тон новостей о Вьетнаме в СМИ этой страны (GDELT); сдвиг праздников (Сольналь, Чусок, Золотая неделя); политические, визовые и авиа-события из новостей, размеченные бесплатным классификатором по словарям (вьетнамский, русский, английский) с силой и сроком влияния; новые авиамаршруты со страницы аэропорта в Википедии. Чувствительность оценивается на помесячных прибытиях по странам; поправка по каждой стране ограничена ±15%, её неопределённость добавляется к интервалу."],
  ["Доли стран в городе", "Берём официальные доли провинции (например, Sở VHTTDL Khánh Hòa), а если их нет — структуру международных рейсов по странам вылета."],
  ["Интервалы", "Сумма за горизонт и её 80% / 95% интервалы считаются по сэмплам модели. Затем интервал расширяется до ошибки, реально наблюдавшейся на истории (бэктест на последних 12 месяцах). Поэтому «± %» в отчёте — честная мера неопределённости."],
  ["Точность", "Средняя абсолютная процентная ошибка (MAPE) на бэктесте указана внизу каждого отчёта. Если она выше 25%, отчёт предупреждает, что прогноз — лишь ориентир."],
  ["Драйверы", "Вклад праздников и сезонности — компоненты модели в среднем за горизонт, в процентах к базовому тренду. Тренд — изменение базового уровня к тем же датам год назад."],
  ["Тексты", "Выводы и рекомендации собираются по шаблонам из посчитанных чисел — без платных нейросетей, поэтому в них не бывает выдуманных цифр."],
  ["Только бесплатные источники", "Статистика Cục Thống kê, Cục Du lịch и провинций; погода MET Norway и NASA POWER; курсы Банка России; Википедия; GDELT; RSS новостей. Платных подписок и ключей сервис не требует."],
  ["Экономия ресурсов", "Модель переобучается только когда выходит новая статистика или раз в неделю; в остальные дни прогноз лишь пересчитывается по сохранённой модели и свежим сигналам — несколько секунд на все города. Точность контролируется дважды: бэктестом при переобучении и сравнением прошлых прогнозов с фактом."],
  ["Сравнение городов", "Методики подсчёта по провинциям различаются. Поэтому в сравнении по умолчанию — индекс (среднее 2019 года = 100), а абсолютные значения сопровождаются предупреждением."],
  ["Ограничения", "Прогноз вероятностный и не учитывает событий, которых ещё нет в данных: внезапные изменения визовых правил, тайфуны, отмену рейсов. Используйте его вместе со знанием своего места."],
];
const EN = [
  ["What we forecast", "Tourist arrivals to a city (international + domestic) over 7, 30 and 90 days. For the country — international arrivals. It is not the number of guests at your venue but the size of the sea you fish in."],
  ["Where data comes from", "Monthly statistics — NSO, the National Tourism Authority and provincial reports (free). Route mix — the airport's Wikipedia page; optionally AeroDataBox's free tier. Events — tourism news (VnExpress, Tuổi Trẻ, VietnamPlus). Holidays — Vietnam's calendar: Tết, Hùng Kings' Day, 30/4–1/5, 2/9 and local festivals. Sources without a connected key are shown as «Demo data»: synthetic data to test the interface, not statistics."],
  ["How the daily series is built", "Statistics are published monthly. We spread each month over days in proportion to flights (or by a weekday profile when there are no flight data). The current, unpublished month is estimated from flights and marked as an estimate."],
  ["Model", "An ensemble of Prophet (yearly and weekly seasonality, Vietnamese holidays) and a seasonal-naive-with-growth model (same days last year × current growth), weighted per horizon by backtest error. The COVID period (Feb 2020 — Dec 2022) is excluded from training. Forecasts are recomputed daily; opening a report recomputes nothing."],
  ["Source-market signals", "On top of the baseline sits a correction per origin country: interest in the destination — views of the city's Wikipedia article in that country's language (a free, open stand-in for search trends that leads trips by weeks); weather at home (colder than normal → more beach demand); the home currency vs VND; the tone of that country's media about Vietnam (GDELT); shifting home holidays (Seollal, Chuseok, Golden Week); political, visa and flight events from the news, tagged by a free dictionary-based classifier (Vietnamese, Russian, English) with strength and duration; new air routes from the airport's Wikipedia page. Sensitivities are estimated on monthly arrivals by market; each country's correction is capped at ±15% and its uncertainty is added to the interval."],
  ["Country shares per city", "Official provincial shares (e.g. Sở VHTTDL Khánh Hòa) when available, otherwise the mix of international flights by country of departure."],
  ["Intervals", "The horizon total and its 80% / 95% intervals come from model samples, then widened to the error actually observed on history (backtest over the last 12 months). The «± %» is an honest measure of uncertainty."],
  ["Accuracy", "Mean absolute percentage error (MAPE) from the backtest is shown at the bottom of every report. Above 25% the report warns that the forecast is only a guide."],
  ["Drivers", "Holiday and seasonal contributions are model components averaged over the horizon, as a percentage of the baseline trend. Trend is the change in the baseline vs the same dates last year."],
  ["Texts", "Conclusions and recommendations are templated from computed numbers — no paid AI, so no invented figures."],
  ["Free sources only", "Statistics from NSO, the National Tourism Authority and provinces; weather from MET Norway and NASA POWER; Bank of Russia FX; Wikipedia; GDELT; news RSS. No paid subscriptions or keys."],
  ["Saving resources", "The model is refitted only when new statistics are published or weekly; other days it re-predicts from the stored model and fresh signals — seconds for all cities. Accuracy is checked twice: backtest at refit and comparing past forecasts with what happened."],
  ["Comparing cities", "Provinces count differently. The comparison defaults to an index (2019 average = 100); absolute values carry a warning."],
  ["Limits", "The forecast is probabilistic and cannot see events not yet in the data: sudden visa changes, typhoons, cancelled routes. Use it together with your knowledge of your place."],
];

export function About() {
  const { t, lang } = usePrefs();
  const items = lang === "ru" ? RU : EN;
  return (
    <div className="mx-auto max-w-page px-4 sm:px-6">
      <div className="pt-5"><Crumbs items={[{ label: t.navAbout }]} /></div>
      <article className="mt-8 max-w-[68ch]">
        <h1 className="text-3xl font-semibold">{t.aboutTitle}</h1>
        <dl className="mt-8 flex flex-col gap-8">
          {items.map(([k, v]) => (
            <div key={k}>
              <dt className="font-display text-lg font-semibold">{k}</dt>
              <dd className="mt-2 leading-relaxed text-muted text-pretty">{v}</dd>
            </div>
          ))}
        </dl>
      </article>
    </div>
  );
}
