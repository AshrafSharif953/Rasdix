# جرد الـ200 ميزة مقابل الكود الحالي

الجرد ده اتعمل بمراجعة الكود نفسه، مش تخمين: كل صف فيه اسم الملف والدالة اللي بتنفّذ الميزة، أو «—» لو مش موجودة. آخر مراجعة: 6 ديسمبر 2026، على كوميت `db7bbda` (الإصدار 0.68.0).

الحالات: **كامل** = موجودة وشغالة وبتغطي اللي مكتوب · **جزئي** = موجودة بشكل ناقص (الناقص مكتوب في العمود الأخير) · **ناقص** = مش موجودة.

## الإجمالي

- كامل: **122** من 200
- جزئي: **50**
- ناقص: **28**

آخر تحديث: 6 ديسمبر 2026 على الإصدار 0.70.0 (بعد تحديث صفوف التسرب والتشفير وقياس الأداء).

| القسم | كامل | جزئي | ناقص |
|---|---|---|---|
| 1. استيراد البيانات ومعالجة الملفات | 10 | 1 | 1 |
| 2. تنظيف البيانات وجودتها | 13 | 3 | 2 |
| 3. التحليل المالي | 12 | 6 | 0 |
| 4. تحليل المنتجات والمبيعات | 11 | 3 | 1 |
| 5. تحليل العملاء | 11 | 4 | 0 |
| 6. اكتشاف المشاكل والتنبيهات | 5 | 5 | 2 |
| 7. التوقعات والتحليل المستقبلي | 5 | 2 | 5 |
| 8. مساعد الذكاء الاصطناعي | 10 | 2 | 0 |
| 9. التقارير والتصدير | 10 | 5 | 1 |
| 10. لوحة القيادة وتجربة الاستخدام | 8 | 4 | 2 |
| 11. إدارة المشاريع والملفات | 7 | 2 | 1 |
| 12. الأمان والخصوصية | 8 | 3 | 2 |
| 13. التحليل المتقدم وإدارة القرارات | 4 | 6 | 3 |
| 14. الاعتمادية والأداء | 5 | 5 | 2 |
| 15. ميزات متقدمة مستقبلية | 0 | 0 | 8 |

## 1. استيراد البيانات ومعالجة الملفات

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 1 | Multi-Format Import | كامل | waznoun/loader.py: ALLOWED (csv, xlsx, xlsm, tsv, txt, json, xml, parquet) + load_bytes | — |
| 2 | Direct Database Connection | كامل | waznoun/dbconnect.py: url_from, list_tables, preview (SQLAlchemy: SQL Server, MySQL/MariaDB, PostgreSQL, SQLite) | — |
| 3 | Multi-File Import | كامل | app.py:890 accept_multiple_files=True ثم دمج الملفات في إطار واحد | — |
| 4 | Smart Column Mapping | كامل | waznoun/schema.py: detect_mapping, detect_kind; dbconnect.suggest_mapping | — |
| 5 | Automatic Data Type Detection | كامل | waznoun/schema.py: parse_dates, to_number, detect_currency, parse_hours | — |
| 6 | Saved Import Profiles | كامل | waznoun/profiles.py + صفحة البيانات (اختيار ملف محفوظ، حفظ، مسح) | — |
| 7 | Incremental Data Import | ناقص | — | كل استيراد بيعيد قراءة الملف كله |
| 8 | Large File Processing | جزئي | waznoun/loader.py: MAX_BYTES + قراءة كاملة في الذاكرة | في حد أقصى للحجم ومفيش قراءة على دفعات |
| 9 | Import Preview | كامل | waznoun/ui/preview.py + page_preview | — |
| 10 | Import Error Report | كامل | loader.check_file/LoadError + schema.validate + cleaning.detect_issues | — |
| 11 | Encoding Detection | كامل | loader.detect_encoding (Windows-1256 وUTF-8) | — |
| 12 | Arabic & English Data Support | كامل | schema + i18n + loader: أرقام عربية، فواصل عشرية، تواريخ يوم-أول | — |

## 2. تنظيف البيانات وجودتها

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 13 | Automatic Duplicate Detection | كامل | cleaning.detect_issues (duplicate_rows) | — |
| 14 | Missing Values Detection | كامل | cleaning.detect_issues (missing) | — |
| 15 | Smart Missing Data Suggestions | جزئي | cleaning: Issue + apply_cleaning (fill_cost_with_median) | فيه اقتراح وتطبيق بموافقة، بس مش لكل نوع عمود |
| 16 | Customer Name Standardization | كامل | waznoun/names.py: norm, groups, suspects, unify, apply_aliases, suggest | — |
| 17 | Product Name Standardization | كامل | app.py:1057-1081 names.suggest/unify/apply_aliases على عمود المنتج | — |
| 18 | Date Format Normalization | كامل | schema.parse_dates + date_order | — |
| 19 | Currency Normalization | كامل | waznoun/fx.py: parse_rates, missing_rates, convert (أسعار يدخلها المستخدم وبتتسجل) | — |
| 20 | Number Format Correction | كامل | schema.to_number (فواصل آلاف وعشرية وأرقام عربية) | — |
| 21 | Outlier Detection | كامل | waznoun/outliers.py: bounds, find_outliers, apply_outliers | — |
| 22 | Invalid Records Detection | كامل | schema.validate + cleaning.detect_issues | — |
| 23 | Negative Value Validation | كامل | cleaning.detect_issues (negative_values) + fix_negative (abs/drop) | — |
| 24 | Data Quality Score | كامل | cleaning.health_score + trust.score | — |
| 25 | Data Quality Dashboard | جزئي | shop.quality_report + page_preview (progress bars) | مفيش لوحة مخصصة بكل المشاكل وعدد السجلات المتأثرة لكل واحدة |
| 26 | Data Change Log | جزئي | audit.record + cleaning log (fix_negative:col:n) + reconcile.changed_not_removed | السجل بيسجل الخطوات، مش كل خلية اتغيرت |
| 27 | Before & After Comparison | كامل | waznoun/reconcile.py: build, totals, removal_reasons | — |
| 28 | Undo Data Cleaning | كامل | undo_fix (الرجوع للبيانات الأصلية) + audit act_undo_clean | رجوع كامل للأصل، مش خطوة بخطوة |
| 29 | Custom Cleaning Rules | ناقص | — | مفيش قواعد يكتبها المستخدم |
| 30 | Data Validation Rules | ناقص | — | فيه تحقق تلقائي، مفيش قواعد إلزامية يحددها المستخدم قبل التحليل |

## 3. التحليل المالي

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 31 | Total Revenue Analysis | كامل | metrics.kpis: revenue | — |
| 32 | Net Revenue Analysis | جزئي | metrics.kpis: بيستثني الطلبات الملغية | مفيش خصومات/مرتجعات كأعمدة مستقلة بتتخصم |
| 33 | Gross Profit Analysis | كامل | metrics.kpis: profit (إيراد - تكلفة) | — |
| 34 | Net Profit Analysis | جزئي | metrics.kpis: profit | مفيش مصروفات تشغيل، فالناتج إجمالي ربح مش صافي ربح |
| 35 | Profit Margin Analysis | كامل | metrics.kpis: margin | — |
| 36 | Gross Margin Analysis | كامل | نفس margin (profit/revenue) | — |
| 37 | Average Order Value | كامل | metrics.kpis: aov | — |
| 38 | Average Selling Price | جزئي | metrics.kpis: units موجودة | مفيش مؤشر ASP جاهز (إيراد/وحدات) |
| 39 | Discount Impact Analysis | كامل | waznoun/discounts.py + كارت الخصومات في صفحة المنتجات | الإيراد مش بيتخصم منه الخصم بالقصد؛ لو عمود الخصم نسبة، بيتحوّل لمبلغ على الإيراد قبل الخصم |
| 40 | Return Impact Analysis | جزئي | cleaning: بيحدد المرتجعات الحقيقية (حالة إرجاع أو إيراد وكمية سالبين) | مفيش تحليل تأثير المرتجعات على الإيراد والربح |
| 41 | Cost Analysis | جزئي | profit = revenue - cost من عمود التكلفة | مفيش تفصيل تكاليف ولا مصادرها |
| 42 | Revenue Growth Rate | كامل | metrics.growth + kpi_deltas | — |
| 43 | Profit Growth Rate | كامل | metrics.kpi_deltas | — |
| 44 | Financial Period Comparison | كامل | waznoun/compare.py: compare_periods, headline | — |
| 45 | Break-Even Analysis | كامل | `waznoun/breakeven.py` | نقطة التعادل بإجمالي الشهر، مع أساس الهامش والتغطية وحالة هامش صفر |
| 46 | Revenue Contribution Analysis | كامل | metrics.by_dimension + products.product_table (share) | — |
| 47 | Profit Contribution Analysis | كامل | products.product_table (profit share) | — |
| 48 | Financial Performance Scorecard | جزئي | waznoun/health.py: health_score (كل نقطة مشروحة) | درجة صحة عامة، مش بطاقة مؤشرات مالية كاملة |

## 4. تحليل المنتجات والمبيعات

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 49 | Best-Selling Products | كامل | products.product_table + insights | — |
| 50 | Worst-Selling Products | كامل | products.product_table (ترتيب تصاعدي) | — |
| 51 | Loss-Making Products | كامل | products.losing_money | — |
| 52 | Product Profitability Ranking | كامل | products.product_table (profit) | — |
| 53 | Product Performance Comparison | كامل | products.compare | — |
| 54 | ABC Analysis | كامل | products.abc_classes | — |
| 55 | Product Sales Trends | كامل | products.declining + charts.trend | — |
| 56 | Product Seasonality Analysis | جزئي | waznoun/seasons.py (رمضان والعيدين) + weekday_pattern | موسمية لكل منتج لوحده مش موجودة |
| 57 | Product Affinity Analysis | كامل | `waznoun/affinity.py` | أزواج المنتجات اللي بتتقاسم نفس الطلب، بمعامل ترابط فوق الصدفة |
| 58 | Product Cannibalization Detection | ناقص | — | — |
| 59 | Sales Channel Analysis | كامل | `waznoun/channels.py` | عمود القناة بيتعرّف عليه من الملف، ومقارنة القنوات بالربح والهامش |
| 60 | Branch Performance Analysis | جزئي | metrics.by_dimension (أي عمود، ومنه المدينة) | مفيش مفهوم فرع صريح ولا مقارنة فروع |
| 61 | Salesperson Performance Analysis | كامل | `waznoun/channels.py` | أداء البائع بالربح والهامش ومتوسط الفاتورة |
| 62 | Sales Concentration Analysis | جزئي | insights: rec_concentration (أعلى 10 عملاء نسبة الإيراد) | على العملاء بس، مش على المنتجات، وتنبيه نصي |
| 63 | Sales Decline Detection | كامل | products.declining, products.stalled | — |

## 5. تحليل العملاء

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 64 | Customer Segmentation | كامل | customers.value_segments + rfm | — |
| 65 | RFM Analysis | كامل | customers.rfm | — |
| 66 | Customer Lifetime Value | كامل | `waznoun/clv.py` | قيمة العميل على المدة اللي اتشاهدت، والفجوات محسوبة |
| 67 | Customer Churn Detection | كامل | waznoun/churn.py: churn_table + صفحة العملاء والتقرير | — (قاعدة زمنية يحددها المستخدم، وسبب من اتنين بس) |
| 68 | New Customer Analysis | كامل | customers.new_vs_returning | — |
| 69 | Returning Customer Analysis | كامل | customers.new_vs_returning, repeat_summary | — |
| 70 | Customer Retention Rate | كامل | `waznoun/retention.py` | نسبة اللي رجعوا الشهر اللي بعده وخلال 3 شهور |
| 71 | Customer Purchase Frequency | كامل | customers.rfm (frequency) | — |
| 72 | Customer Purchase Behavior | جزئي | customers.customer_table | ملف لكل عميل، مفيش تحليل سلوك (توقيت، سلة، تكرار) |
| 73 | High-Value Customer Detection | كامل | customers.value_segments | — |
| 74 | Inactive Customer Detection | جزئي | customers.rfm (Lost) | — |
| 75 | Customer Revenue Contribution | كامل | customers.customer_table (share) | — |
| 76 | Customer Profitability Analysis | كامل | customers.customer_table (profit لكل عميل) | — |
| 77 | Customer Cohort Analysis | كامل | `waznoun/retention.py` | جدول دفعات شهر × شهر، والشهور اللي الملف ماوصلّهاش بتفضل فاضية |
| 78 | Customer Concentration Risk | جزئي | insights: rec_concentration | تنبيه واحد، مش تحليل مخاطر |

## 6. اكتشاف المشاكل والتنبيهات

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 79 | Unusual Revenue Drop Detection | كامل | anomaly.daily_revenue_anomalies | — |
| 80 | Unexpected Profit Decline Detection | جزئي | anomaly.segment_changes + decisions.rank | مفيش كاشف مخصص لتراجع الربح |
| 81 | Abnormal Return Rate Detection | جزئي | anomaly.cancellation_anomalies | على الإلغاء، مش على المرتجعات |
| 82 | Unusual Discount Detection | كامل | `waznoun/discounts.py` | قفزات الخصم مجمّعة على اليوم وبحد أدنى 5 نقاط |
| 83 | Suspicious Transaction Detection | جزئي | anomaly.order_value_outliers | قيم شاذة، مفيش كشف احتيال/مراجعة |
| 84 | Unusual Order Value Detection | كامل | anomaly.order_value_outliers | — |
| 85 | Sales Pattern Change Detection | كامل | anomaly.segment_changes | — |
| 86 | Margin Erosion Detection | كامل | waznoun/anomaly.py margin_erosion + detect_all | — |
| 87 | Duplicate Transaction Alerts | جزئي | cleaning (duplicate_rows) | بيكتشف التكرار وقت التنظيف، مفيش تنبيه |
| 88 | Data Quality Alerts | جزئي | cleaning.health_score + trust.headline | عرض، مش تنبيه |
| 89 | Custom KPI Alerts | ناقص | — | — |
| 90 | Threshold-Based Notifications | ناقص | — | مفيش نظام إشعارات |

## 7. التوقعات والتحليل المستقبلي

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 91 | Sales Forecasting | كامل | waznoun/forecast.py: forecast_revenue | — |
| 92 | Revenue Forecasting | كامل | نفس forecast_revenue | — |
| 93 | Profit Forecasting | ناقص | — | التوقع على الإيراد بس |
| 94 | Demand Forecasting | ناقص | — | مفيش توقع وحدات |
| 95 | Product-Level Forecasting | ناقص | — | — |
| 96 | Seasonal Forecasting | كامل | forecast (weekday/month) + seasons (رمضان والعيدين) | — |
| 97 | Customer Churn Prediction | ناقص | — | — |
| 98 | Forecast Confidence Intervals | كامل | forecast: uncertainty interval | — |
| 99 | Forecast Accuracy Tracking | جزئي | forecast._mape (خطأ داخلي) | بيتحسب للاختبار، مفيش تتبع عبر الزمن للمستخدم |
| 100 | Forecast vs Actual Comparison | ناقص | — | — |
| 101 | What-If Scenario Analysis | كامل | bridge.scenario + app.py scenario_section | — |
| 102 | Optimistic/Realistic/Conservative | جزئي | bridge.scenario (سلايدرز) | سيناريو واحد كل مرة، مفيش الثلاثة مع بعض |

## 8. مساعد الذكاء الاصطناعي

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 103 | Ask Your Data | كامل | waznoun/assistant.py: ask | — |
| 104 | Automatic Insight Generation | كامل | waznoun/insights.py: recommendations | — |
| 105 | Profit Decline Explanation | كامل | bridge (حجم/سعر/مزيج) + decisions.rank | — |
| 106 | Sales Trend Explanation | كامل | insights + anomaly (أسباب بلغة بسيطة) | — |
| 107 | Natural Language Reporting | كامل | status.status_lines + brief.note_paragraph | — |
| 108 | AI Chart Recommendations | كامل | charts.auto_chart + insights.chart_notes | — |
| 109 | AI Business Recommendations | كامل | insights.recommendations (كل توصية بأرقامها) | — |
| 110 | Automated Executive Summary | كامل | brief.build_brief (PDF صفحة واحدة) | — |
| 111 | Evidence-Based Answers | كامل | assistant.Answer بيرفق الأرقام المستخدمة | — |
| 112 | Source-Aware AI | جزئي | الإجابة بتذكر الأرقام والأعمدة | مفيش تتبع مصدر لكل رقم (صفوف/ملف/وقت) |
| 113 | AI Confidence Disclosure | جزئي | assistant بيرجع إجابة محدودة لما السؤال مش مفهوم | مفيش إفصاح صريح عن عدم كفاية البيانات |
| 114 | Arabic & English AI Assistant | كامل | assistant.ask(ar/en) | — |

## 9. التقارير والتصدير

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 115 | PDF Report Export | كامل | reports.build_pdf (ReportLab، عربي) | — |
| 116 | Excel Report Export | كامل | reports.build_excel + build_data_excel | — |
| 117 | Custom Report Builder | جزئي | dashboards.py (widgets) + اختيار أقسام | بناء تقرير مخصص بالكامل مش موجود |
| 118 | Executive Summary Report | كامل | brief.build_brief | — |
| 119 | Financial Performance Report | كامل | PDF: الإيراد/الربح/الهامش | — |
| 120 | Sales Performance Report | كامل | PDF + صفحة sales | — |
| 121 | Customer Analytics Report | جزئي | PDF فيه قسم عملاء | تقرير عملاء مستقل مش موجود |
| 122 | Product Profitability Report | كامل | PDF + products.product_table | — |
| 123 | Data Quality Report | جزئي | reconcile + quality_report + ملف Excel منظف | تقرير جودة مستقل مش موجود |
| 124 | Forecast Report | جزئي | قسم التوقع في الـPDF | تقرير توقعات مستقل مش موجود |
| 125 | Comparison Report | كامل | compare page + CSV | — |
| 126 | Scheduled Reports | ناقص | — | فيه استيراد أسبوعي مجدول، مفيش تقارير مجدولة |
| 127 | Branded Reports | جزئي | اسم النشاط في الـPDF (biz) | مفيش لوجو ولا ألوان للشركة |
| 128 | Multilingual Reports | كامل | reports بلغتين (ar/en) | — |
| 129 | Custom Date Range Reports | كامل | filters.apply_filters | — |
| 130 | Print-Ready Reports | كامل | PDF A4 جاهز للطباعة | — |

## 10. لوحة القيادة وتجربة الاستخدام

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 131 | Executive Dashboard | كامل | autodash.build + page_overview | — |
| 132 | Customizable Dashboard | كامل | dashboards.py: load/save/clean_widget | — |
| 133 | Interactive Charts | كامل | charts.py (Plotly) | — |
| 134 | Drill-Down Analytics | جزئي | تفاصيل منتج (drill) + CSV بكل الصفوف | مفيش تنقل من مؤشر لأصله في كل الصفحات |
| 135 | Cross-Filtering | ناقص | — | — |
| 136 | Saved Views | جزئي | dashboards محفوظة لكل مستخدم | الفلاتر نفسها مش بتتحفظ كـview |
| 137 | Comparison Widgets | كامل | charts.monthly_compare + kpi_deltas | — |
| 138 | KPI Cards | كامل | app.py KPI cards | — |
| 139 | Dark & Light Themes | كامل | theme.css(dark) + زر | — |
| 140 | Arabic RTL Interface | كامل | theme + i18n (RTL كامل) | — |
| 141 | Multi-Language Interface | كامل | 5 لغات: ar/en/fr/es/tr | — |
| 142 | Responsive Interface | جزئي | theme.py: 3 قواعد @media | مفيش اختبار على أحجام شاشات |
| 143 | Guided Onboarding | ناقص | — | — |
| 144 | Contextual Help | جزئي | captions وشرح تحت كل قسم | مفيش مساعدة سياقية قابلة للفتح |

## 11. إدارة المشاريع والملفات

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 145 | Multiple Business Projects | كامل | store.path_for + data/projects | — |
| 146 | Saved Analysis Sessions | كامل | store.save_project/load_project | — |
| 147 | Project Templates | ناقص | — | templates.py للأنواع غير المبيعات، مش قوالب مشروع |
| 148 | Reusable Analysis Configurations | كامل | المشروع بيحفظ التنظيف والفلاتر | — |
| 149 | Project Backup | كامل | backup.export_bytes | — |
| 150 | Project Restore | كامل | backup.restore_bytes | — |
| 151 | Project Export & Import | كامل | نفس ملف النسخة الاحتياطية | — |
| 152 | Analysis History | جزئي | audit.events (سجل عمليات) | مفيش سجل تحليلات بنتائجها |
| 153 | Data Source Management | كامل | waznoun/sources.py: list/add/remove/refresh | — |
| 154 | Project-Level Settings | جزئي | إعدادات المشروع محفوظة جوه المشروع | مفيش شاشة إعدادات لكل مشروع |

## 12. الأمان والخصوصية

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 155 | Offline-First Architecture | كامل | webmode.is_web + تشغيل محلي | — |
| 156 | Local Data Processing | كامل | كل التحليل محلي | — |
| 157 | No Mandatory Cloud Upload | كامل | النسخة الأوفلاين مش بترفع حاجة | — |
| 158 | Local Encryption | كامل | waznoun/sealed.py + store.save_project | — (AES-256-GCM، مفتاح جهاز أو كلمة سر) |
| 159 | Secure Database Credentials | كامل | dbconnect: keyring (OS keychain), redact | — |
| 160 | Role-Based Access Control | كامل | accounts.can/set_role | — |
| 161 | Audit Logs | كامل | audit.record/events + تصدير CSV | — |
| 162 | Session Management | جزئي | accounts.login/locked_for + خروج | مفيش إدارة جلسات متعددة/انتهاء صلاحية |
| 163 | Automatic Backup | جزئي | imports بيحفظ نسخة لكل استيراد أسبوعي | مفيش نسخة تلقائية للمشروع نفسه |
| 164 | Secure Data Deletion | جزئي | store.delete_project | حذف الملفات من القرص بدون مسح آمن |
| 165 | Privacy Mode | كامل | reports.mask_customers (إخفاء أسماء العملاء) | — |
| 166 | Data Retention Controls | ناقص | — | — |
| 167 | Read-Only Database Mode | كامل | dbconnect.is_select + write_query error | — |

## 13. التحليل المتقدم وإدارة القرارات

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 168 | Management Scorecard | جزئي | health.health_score (0-100 بشرح) | مش بطاقة إدارة بمؤشرات متعددة |
| 169 | KPI Benchmarking | كامل | waznoun/targets.py compare_kpis + كارت المستهدفات في النظرة العامة | المقارنة على الفترة المعروضة على الشاشة، والكارت مش بيقول الفترة |
| 170 | Budget vs Actual Analysis | كامل | waznoun/targets.py compare_months + كارت الموازنة في صفحة المبيعات | — |
| 171 | Variance Analysis | كامل | bridge.bridge (حجم/سعر/مزيج) | — |
| 172 | Root Cause Investigation | جزئي | bridge + insights (العوامل المرتبطة) | على الإيراد بس، مش على أي مؤشر |
| 173 | Profit Leakage Analysis | جزئي | products.losing_money + insights | بيحدد المنتجات الخاسرة، مش تسرب الربح بالكامل |
| 174 | Working Capital Analysis | ناقص | — | — |
| 175 | Inventory Turnover Analysis | جزئي | shop.stock_tools (حركة مخزون لمتجر) | مفيش تحليل دوران مخزون حقيقي |
| 176 | Stockout Risk Analysis | جزئي | shop.stock_tools (قائمة إعادة طلب) | تقدير مبني على معدل بيع بسيط |
| 177 | Supplier Performance Analysis | ناقص | — | — |
| 178 | Regional Performance Analysis | كامل | customers.city_table + metrics.by_dimension | — |
| 179 | Sales Pipeline Analysis | ناقص | — | — |
| 180 | Decision Scenario Comparison | جزئي | bridge.scenario (سيناريو واحد) | مفيش مقارنة سيناريوهات جنب بعض |

## 14. الاعتمادية والأداء

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 181 | Automatic Error Recovery | جزئي | try/except حول القراءة والتحليل + المشروع محفوظ | مفيش استرجاع تلقائي لخطوة فشلت |
| 182 | Crash Recovery | جزئي | المشروع والتنظيف محفوظين على القرص | مفيش استعادة تلقائية لحالة الجلسة |
| 183 | Processing Progress Indicator | جزئي | شريط تقدم في رفع/فحص الجودة | مفيش تقدم لمراحل التحليل الطويلة |
| 184 | Background Processing | جزئي | خيوط في عدّاد الفتح وفتح المتصفح | التحليل نفسه متزامن |
| 185 | Memory-Efficient Processing | ناقص | — | مفيش تحويل أنواع لتقليل الذاكرة ولا معالجة على دفعات |
| 186 | Performance Monitoring | كامل | scripts/bench_large.py + docs/METHODOLOGY.md | — (قياس المسار كله وذروة الذاكرة) |
| 187 | Detailed Error Messages | كامل | رسائل خطأ مترجمة لكل حالة مع السبب | — |
| 188 | Automated Regression Tests | كامل | 549 تست + اختبار كل صفحة بلغتين في CI | — |
| 189 | Data Integrity Validation | كامل | reconcile (قبل/بعد/داخل التحليل) | — |
| 190 | Reproducible Analysis | كامل | المشروع بيحفظ الملف والتنظيف والفلاتر | — |
| 191 | Calculation Transparency | كامل | trust.py + شرح كل نقطة في health + صيغ المؤشرات | — |
| 192 | Dependency Health Checks | جزئي | scripts/check_bundle.py في CI + requirements | فحص وقت البناء، مش وقت التشغيل |

## 15. ميزات متقدمة مستقبلية

| # | الميزة | الحالة | الدليل في الكود | الناقص |
|---|---|---|---|---|
| 193 | Multi-User Collaboration | ناقص | — | — |
| 194 | Centralized Company Workspace | ناقص | — | — |
| 195 | Scheduled Database Sync | ناقص | — | — |
| 196 | API Integration | ناقص | — | — |
| 197 | CRM Integration | ناقص | — | — |
| 198 | ERP Integration | ناقص | — | — |
| 199 | Webhook Notifications | ناقص | — | — |
| 200 | Custom Analytics Plugins | ناقص | — | — |

---

## ملاحظات على الجرد

- «كامل» هنا معناها إن الميزة موجودة في الكود ومستخدمة في صفحة أو مغطاة بتست؛ مش معناها إن حد جربها على بيانات شركة حقيقية.
- الميزات 193-200 (تعاون متعدد المستخدمين، API، CRM/ERP، Webhook، Plugins) مش موجودة خالص، ودي شغل بنية تحتية كبير مش تحسين.
- في حاجات «جزئي» ناقصها بيانات مش كود: تحليل القنوات والمندوبين والموردين والمخزون محتاج أعمدة في الملف مش موجودة في الـschema الحالي.
