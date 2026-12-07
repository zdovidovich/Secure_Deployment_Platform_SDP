РЕЗЮМЕ

Курсовая работа: __ с., __ рис., __ табл., __ источников.

DEVSECOPS, АВТОМАТИЗАЦИЯ РАЗВЁРТЫВАНИЯ, КОНТЕЙНИЗАЦИЯ, DOCKER, ANSIBLE, БЕЗОПАСНОСТЬ ИНФРАСТРУКТУРЫ, TRIVY, HADOLINT, FAIL2BAN, SELINUX, FIREWALLD, CI/CD, REST API, SSE, TELEGRAM BOT.

Объект исследования: процесс развёртывания контейнеризированных приложений и инфраструктура целевых хостов.

Предмет исследования: методы и инструменты автоматизации развёртывания Docker-контейнеров с интеграцией практик безопасности на всех этапах цикла поставки ПО.

Цель работы: разработка веб-платформы безопасного развёртывания (SDP — Secure Deployment Platform) для автоматизированной поставки Docker-контейнеров на целевые хосты со встроенными механизмами контроля безопасности образов, харденинга инфраструктуры и интеграции в CI/CD-процессы.

Задачи работы:
1. Исследовать теоретические основы DevSecOps и существующие инструменты автоматизации безопасности.
2. Спроектировать архитектуру платформы, обеспечивающую однотипное использование её как человеком через веб-интерфейс, так и средствами непрерывной интеграции через программный интерфейс.
3. Реализовать многоуровневый контроль безопасности артефактов: статический анализ Dockerfile (Hadolint) и сканирование образов на уязвимости (Trivy) с настраиваемым порогом блокировки развёртывания.
4. Реализовать автоматизированный харденинг целевых хостов средствами Ansible: усиление конфигурации SSH, настройка Fail2Ban, файрвола firewalld, мандатного контроля доступа SELinux, а также ограничение ресурсов и перевод корневой файловой системы контейнера в режим «только чтение».
5. Обеспечить наблюдаемость процесса развёртывания: трансляцию логов Ansible в реальном времени и внеполосное оповещение оператора о ходе деплоя.
6. Провести тестирование платформы и оценить эффективность внедрённых механизмов.

Методы исследования: анализ и синтез научной и технической литературы, сравнительный анализ инструментов безопасности, теоретическое моделирование архитектуры решения и модели угроз, практическая апробация на тестовых стендах, модульное и интеграционное тестирование.

Исследования и разработки. Исследованы технологические основы DevSecOps и модель Security as Code. Разработана архитектура платформы, включающая веб-интерфейс для интерактивного развёртывания, документированный REST API (Swagger/OpenAPI) для интеграции в CI/CD-пайплайны и механизм трансляции событий развёртывания по протоколу Server-Sent Events. Реализованы подсистема аутентификации по API-ключу с защитой от перебора (ограничение частоты запросов), журналирование действий (audit log) и автоматическая настройка безопасности целевых хостов ролями Ansible. Внедрены статический анализ Dockerfile и сканирование образов на уязвимости с возможностью блокировки развёртывания при достижении заданного уровня критичности; реализованы применение лимитов CPU и памяти, монтирование томов и переменных окружения, запуск контейнера с корневой файловой системой «только чтение», а также поддержка двух источников образа — TAR-архива и приватного реестра. Разработан модуль уведомлений о результатах развёртывания в Telegram. Платформа поддерживает одновременное развёртывание на несколько целевых хостов и протестирована на Ubuntu Server 24.04, Debian 12, Rocky Linux 10.1, CentOS 10 и Fedora Server 43.

Элементы научной новизны: на практических примерах доказана работоспособность комплексного подхода к безопасности развёртывания, сочетающего инфраструктурный харденинг, статический анализ и сканирование артефактов в едином конвейере; предложен механизм порога блокировки развёртывания по результатам сканирования уязвимостей, позволяющий встроить платформу в CI/CD-пайплайн как контрольную точку качества безопасности; реализована модель декларативного описания требований безопасности деплоя, передаваемая из пайплайна через единую форму API-запроса без изменения конфигурации сервера.

Практическая значимость: полученная платформа сокращает время подготовки целевого хоста к эксплуатации и снижает вероятность развёртывания уязвимого образа за счёт автоматизации рутинных операций харденинга и контроля артефактов; результаты работы могут быть использованы как основа для построения внутренних платформ доставки ПО учебного и промышленного назначения.

Область возможного практического применения: деятельность DevOps-инженеров и специалистов по информационной безопасности в сфере автоматизации развёртывания приложений, деятельность организаций по внедрению практик DevSecOps в процессы непрерывной интеграции и доставки.

Автор работы подтверждает, что приведённый в курсовой работе расчётно-аналитический материал правильно и объективно отражает состояние исследуемого процесса, а все заимствованные из литературных и других источников теоретические, методологические и методические положения и концепции сопровождаются ссылками на их авторов.


SUMMARY

Course work: __ pp., __ figs., __ tables, __ references.

DEVSECOPS, DEPLOYMENT AUTOMATION, CONTAINERIZATION, DOCKER, ANSIBLE, INFRASTRUCTURE SECURITY, TRIVY, HADOLINT, FAIL2BAN, SELINUX, FIREWALLD, CI/CD, REST API, SSE, TELEGRAM BOT.

Object of research: the deployment process of containerized applications and the infrastructure of target hosts.

Subject of research: methods and tools for automating Docker container deployment with security practices integrated into every stage of the software delivery lifecycle.

Purpose of the work: to develop a secure deployment web platform (SDP — Secure Deployment Platform) for automated delivery of Docker containers to target hosts with built-in mechanisms for image security control, infrastructure hardening, and CI/CD integration.

Tasks of the work:
1. Investigate the theoretical foundations of DevSecOps and existing security automation tools.
2. Design a platform architecture that provides equivalent usage by a human through the web interface and by continuous-integration tooling through the programmatic interface.
3. Implement multi-level security control of artifacts: static Dockerfile analysis (Hadolint) and image vulnerability scanning (Trivy) with a configurable deployment-blocking threshold.
4. Implement automated hardening of target hosts with Ansible: SSH configuration strengthening, Fail2Ban setup, firewalld configuration, SELinux mandatory access control, as well as container resource limits and a read-only root filesystem.
5. Ensure deployment observability: real-time streaming of Ansible logs and out-of-band operator notification about the deployment progress.
6. Test the platform and evaluate the effectiveness of the implemented mechanisms.

Research methods: analysis and synthesis of scientific and technical literature, comparative analysis of security tools, theoretical modeling of the system architecture and of the threat model, practical validation on testbeds, unit and integration testing.

Research and development. The technological foundations of DevSecOps and the Security as Code model were investigated. The platform architecture was developed, comprising a web interface for interactive deployment, a documented REST API (Swagger/OpenAPI) for CI/CD pipeline integration, and a deployment event streaming mechanism over Server-Sent Events. The API-key authentication subsystem with brute-force protection (rate limiting), action audit logging, and automated security configuration of target hosts by Ansible roles were implemented. Static Dockerfile analysis and image vulnerability scanning with the ability to block a deployment upon reaching a specified severity level were introduced; CPU and memory limits, volume mounts and environment variables, and running the container with a read-only root filesystem were implemented, along with support for two image sources — a TAR archive and a private registry. A Telegram notification module for deployment results was developed. The platform supports simultaneous deployment to multiple target hosts and was verified on Ubuntu Server 24.04, Debian 12, Rocky Linux 10.1, CentOS 10, and Fedora Server 43.

Elements of scientific novelty: the feasibility of a comprehensive approach to deployment security combining infrastructure hardening, static analysis, and artifact scanning within a single pipeline was demonstrated on practical examples; a deployment-blocking threshold mechanism based on vulnerability scan results is proposed, allowing the platform to be embedded in a CI/CD pipeline as a security quality gate; a model of declarative description of deployment security requirements, passed from the pipeline via a single API request form without changing the server configuration, was implemented.

Practical significance: the resulting platform reduces the time required to prepare a target host for operation and lowers the probability of deploying a vulnerable image by automating routine hardening and artifact control operations. The results can be used as a basis for building internal software delivery platforms for educational and industrial purposes.

Field of possible practical application: activities of DevOps engineers and information security specialists in the field of application deployment automation, and activities of organizations implementing DevSecOps practices in continuous integration and continuous delivery processes.

The author confirms that the analytical material presented in the course work correctly and objectively reflects the state of the researched process, and that all theoretical, methodological and procedural provisions and concepts borrowed from literature and other sources are accompanied by references to their authors.
