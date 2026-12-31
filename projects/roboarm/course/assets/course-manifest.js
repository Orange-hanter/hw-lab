// Course structure shared by navigation, docs checks, and future generated views.
window.RoboArmCourse = {
  sections: [
    {
      title: 'Документация',
      items: [
        { href: 'index.html', label: 'Введение' },
        {
          href: 'glossary.html',
          label: 'Глоссарий',
          icon: '📖',
          description: 'Двуязычный (RU/EN) справочник терминов курса с перекрёстными ссылками на разделы.',
        },
      ],
    },
    {
      title: 'Кинематика',
      items: [
        {
          href: 'basics.html',
          label: 'Базовые принципы',
          icon: '§1',
          description: 'Звенья, сочленения, степени свободы, системы координат, однородные преобразования, рабочее пространство.',
        },
        {
          href: 'forward-kinematics.html',
          label: 'Прямая кинематика',
          icon: '§2',
          iconColor: 'orange',
          description: 'Цепочки матриц, плоская 2R-рука, формулы для 6-DOF, скорости, якобиан, сингулярности.',
        },
        {
          href: 'inverse-kinematics.html',
          label: 'Обратная кинематика',
          icon: '§3',
          iconColor: 'green',
          description: 'Геометрия, тригонометрические подстановки, развязка кисти, ориентация RPY, DLS, ограничения.',
        },
        {
          href: 'playground.html',
          label: 'FK/IK playground',
          icon: '▶',
          description: 'Слайдеры суставов, цель TCP, ветви «локоть вверх/вниз» и визуальная проверка формул.',
        },
        {
          href: 'dh-parameters.html',
          label: 'DH-параметры',
          icon: '§4',
          iconColor: 'purple',
          description: 'Классическая и модифицированная нотация, правила построения, таблица для RoboArm, частые ошибки.',
        },
      ],
    },
    {
      title: 'Механика',
      items: [
        {
          href: 'mechanics-joints.html',
          label: 'Типы соединений',
          icon: '§5',
          description: 'Кинематические пары, передачи: зубчатые, ременные, червячные, планетарные, гармонические. Обзор подшипников.',
        },
        {
          href: 'mechanics-bearings.html',
          label: 'Подшипники',
          icon: '§6',
          iconColor: 'orange',
          description: 'Типы, нагрузки, расчёт ресурса, посадки в FDM-печати. Отдельно — поворотный узел в основании руки.',
        },
        {
          href: 'mechanics-actuators.html',
          label: 'Актуаторы',
          icon: '§7',
          iconColor: 'green',
          description: 'DC, BLDC, шаговые и сервоприводы. Принцип работы, кривые момент–скорость, выбор по задаче.',
        },
        {
          href: 'mechanics-motors.html',
          label: 'Выбор моторов',
          icon: '§8',
          iconColor: 'purple',
          description: 'Расчёт моментов в каждом суставе, передаточные числа, запас, тепло, RMS-нагрузка. Числа для RoboArm.',
        },
        {
          href: 'mechanics-feedback.html',
          label: 'Обратная связь',
          icon: '§9',
          description: 'Энкодеры, потенциометры, IMU, токовые датчики. ПИД. Что встроено в хобби-серво и что добавить.',
        },
        {
          href: 'mechanics-dynamics.html',
          label: 'Динамика и нагрузки',
          icon: '§10',
          iconColor: 'orange',
          description: 'Лагранжев формализм, уравнение движения, статические и динамические моменты, RMS-расчёт.',
        },
      ],
    },
    {
      title: 'Конструкция',
      items: [
        {
          href: 'parts-3d.html',
          label: '3D-модель деталей',
          icon: '§11',
          iconColor: 'green',
          description: 'Интерактивный обзор печатных и покупных компонентов: сборка ↔ разнесённый вид, ссылки на готовые open-source модели (EEZYbotARM, BCN3D Moveo, SO-ARM100, MeArm).',
        },
      ],
    },
    {
      title: 'Сборка и калибровка',
      items: [
        {
          href: 'calibration.html',
          label: 'Калибровка и первое движение',
          icon: '§12',
          iconColor: 'green',
          description: 'Калибровка каналов PWM, определение нулевых положений, знаки вращения суставов, проверка пределов хода.',
        },
        {
          href: 'firmware.html',
          label: 'Прошивка FK/IK на ESP32',
          icon: '§13',
          iconColor: 'orange',
          description: 'Структура прошивки ESP32, радианы внутри, FK/IK перед PWM, лимиты суставов и Serial-команды для проверки.',
        },
        {
          href: 'trajectories.html',
          label: 'Траектории и плавное движение',
          icon: '§14',
          iconColor: 'purple',
          description: 'Плавные траектории суставов и TCP, профили скорости и ускорения, синхронный приезд суставов без рывков.',
        },
        {
          href: 'accuracy-debugging.html',
          label: 'Ошибки, люфт и точность',
          icon: '§15',
          description: 'Диагностика промаха TCP: калибровка, люфт, гибкость пластика, deadband сервопривода, питание и нагрев.',
        },
        {
          href: 'safety-limits.html',
          label: 'Безопасность и ограничения',
          icon: '§16',
          iconColor: 'orange',
          description: 'Лимиты суставов и рабочего пространства, запретные зоны, самостолкновения, slow mode и аварийная остановка.',
        },
        {
          href: 'capstone-projects.html',
          label: 'Финальные мини-проекты',
          icon: '§17',
          iconColor: 'green',
          description: 'Практические проекты: pick-and-place, сортировка зон, рисование, повтор траекторий, веб-управление и камера.',
        },
      ],
    },
  ],
};
