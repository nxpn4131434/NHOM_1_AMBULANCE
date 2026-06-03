/* USER CODE BEGIN Header */
/*
 * STM32F103C8T6 Bluepill - KT_ROBOT main.c
 *
 * CLOCK:
 * HSE 8MHz, PLL x9, SYSCLK 72MHz
 * APB1 /2 = 36MHz, APB1 Timer Clock = 72MHz
 * APB2 /1 = 72MHz
 * LSE Disable because PC14/PC15 are used as GPIO/EXTI
 *
 * PIN MAP:
 *
 * Ultrasonic:
 * PB0 = TRIG_F  -> Output
 * PB6 = TRIG_B  -> Output
 * PB7 = ECHO_F  -> Input
 * PB1 = ECHO_B  -> Input
 *
 * Encoder:
 * PC14 = A2 = ENC1_A -> EXTI14
 * PA3  = A3 = ENC1_B -> EXTI3
 * PA2  = A4 = ENC2_A -> EXTI2
 * PA8  = A5 = ENC2_B -> EXTI8
 *
 * Limit switch:
 * PC15 = D6  = LIMIT_1 -> EXTI15
 * PA0  = D11 = LIMIT_2 -> EXTI0
 * PA1  = D12 = LIMIT_3 -> EXTI1
 *
 * L298:
 * PA15 = D7  = MTA_EN  -> Output
 * PB3  = D8  = MTA_IN1 -> Output
 * PB4  = D9  = MTA_IN2 -> Output
 * PB5  = D10 = MTB_IN4 -> Output
 * PB12 = B12 = MTB_IN3 -> Output
 * PB13 = B13 = MTB_EN  -> Output
 *
 * LED:
 * PC13 = LED_MODE  -> Output, active-high
 * PB14 = LED_POWER -> Output, active-high
 *
 * Communication:
 * PB8  = I2C1_SDA
 * PB9  = I2C1_SCL
 * PA9  = USART1_TX
 * PA10 = USART1_RX
 * PB15 = INT input
 */
/* USER CODE END Header */

#include "main.h"
#include <stdio.h>
#include <string.h>

/* Private variables ---------------------------------------------------------*/
I2C_HandleTypeDef hi2c1;
TIM_HandleTypeDef htim2;
UART_HandleTypeDef huart1;

/* USER CODE BEGIN PV */

volatile int32_t enc1_count = 0;
volatile int32_t enc2_count = 0;

volatile uint8_t enc1_prev_state = 0;
volatile uint8_t enc2_prev_state = 0;

volatile uint8_t limit1_pressed = 0;
volatile uint8_t limit2_pressed = 0;
volatile uint8_t limit3_pressed = 0;

/*
 * Limit switch polarity.
 * 0 = active-high wiring/module: open reads LOW, pressed reads HIGH.
 * 1 = active-low wiring/module: open reads HIGH, pressed reads LOW.
 *
 * Current wiring: LIMIT_1 is active-low; LIMIT_2 and LIMIT_3 are active-high.
 */
#define LIMIT1_ACTIVE_LOW 1
#define LIMIT2_ACTIVE_LOW 0
#define LIMIT3_ACTIVE_LOW 0

/* UART command receive buffer */
static char uart_rx_buf[128];
static uint8_t uart_rx_idx = 0;
static volatile uint8_t cmd_ready = 0;

/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_TIM2_Init(void);
static void MX_I2C1_Init(void);
static void MX_USART1_UART_Init(void);

/* USER CODE BEGIN PFP */

static void delay_us(uint16_t us);
static uint32_t tim2_elapsed_us(uint16_t start);

static int32_t ultrasonic_read_cm(GPIO_TypeDef *trig_port, uint16_t trig_pin,
                                  GPIO_TypeDef *echo_port, uint16_t echo_pin);

static void encoder_init_state(void);
static void encoder_update(volatile int32_t *count,
                           volatile uint8_t *prev_state, uint8_t a, uint8_t b,
                           uint8_t inverted);

static void update_limit_state(void);

static void motor_stop(void);
static void motor_a_drive(int8_t dir);
static void motor_b_drive(int8_t dir);
static void motor_forward(void);
static void motor_backward(void);
static void motor_turn_left(void);
static void motor_turn_right(void);

static void uart_print(const char *s);
static void uart_process_command(char *cmd);

/* USER CODE END PFP */

/* USER CODE BEGIN 0 */

static void uart_print(const char *s) {
  HAL_UART_Transmit(&huart1, (uint8_t *)s, strlen(s), 100);
}

static void delay_us(uint16_t us) {
  __HAL_TIM_SET_COUNTER(&htim2, 0);

  while (__HAL_TIM_GET_COUNTER(&htim2) < us) {
    /* wait */
  }
}

static uint32_t tim2_elapsed_us(uint16_t start) {
  uint16_t now = __HAL_TIM_GET_COUNTER(&htim2);
  return (uint16_t)(now - start);
}

static int32_t ultrasonic_read_cm(GPIO_TypeDef *trig_port, uint16_t trig_pin,
                                  GPIO_TypeDef *echo_port, uint16_t echo_pin) {
  uint16_t wait_start = 0;
  uint16_t pulse_start = 0;
  uint32_t pulse_width = 0;

  HAL_GPIO_WritePin(trig_port, trig_pin, GPIO_PIN_RESET);
  delay_us(2);

  HAL_GPIO_WritePin(trig_port, trig_pin, GPIO_PIN_SET);
  delay_us(10);
  HAL_GPIO_WritePin(trig_port, trig_pin, GPIO_PIN_RESET);

  wait_start = __HAL_TIM_GET_COUNTER(&htim2);

  while (HAL_GPIO_ReadPin(echo_port, echo_pin) == GPIO_PIN_RESET) {
    if (tim2_elapsed_us(wait_start) > 30000) {
      return -1;
    }
  }

  pulse_start = __HAL_TIM_GET_COUNTER(&htim2);

  while (HAL_GPIO_ReadPin(echo_port, echo_pin) == GPIO_PIN_SET) {
    if (tim2_elapsed_us(pulse_start) > 30000) {
      return -1;
    }
  }

  pulse_width = tim2_elapsed_us(pulse_start);

  /*
   * HC-SR04 approximate formula:
   * distance_cm = echo_time_us / 58
   */
  return (int32_t)(pulse_width / 58);
}

static void encoder_init_state(void) {
  uint8_t enc1_a = HAL_GPIO_ReadPin(GPIOC, GPIO_PIN_14);
  uint8_t enc1_b = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_3);

  uint8_t enc2_a = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_2);
  uint8_t enc2_b = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_8);

  enc1_prev_state = (enc1_a << 1) | enc1_b;
  enc2_prev_state = (enc2_a << 1) | enc2_b;
}

static void encoder_update(volatile int32_t *count,
                           volatile uint8_t *prev_state, uint8_t a, uint8_t b,
                           uint8_t inverted) {
  uint8_t curr_state = (a << 1) | b;
  uint8_t prev = *prev_state;
  
  if (curr_state == prev) return;

  int8_t delta = 0;
  switch (prev) {
    case 0: if (curr_state == 1) delta = 1; else if (curr_state == 2) delta = -1; break;
    case 1: if (curr_state == 3) delta = 1; else if (curr_state == 0) delta = -1; break;
    case 2: if (curr_state == 0) delta = 1; else if (curr_state == 3) delta = -1; break;
    case 3: if (curr_state == 2) delta = 1; else if (curr_state == 1) delta = -1; break;
  }

  if (inverted) delta = -delta;
  (*count) += delta;
  
  *prev_state = curr_state;
}

static uint8_t limit_pin_pressed(GPIO_PinState raw_state, uint8_t active_low) {
  if (active_low) {
    return raw_state == GPIO_PIN_RESET;
  }
  return raw_state == GPIO_PIN_SET;
}

static void update_limit_state(void) {
  limit1_pressed = limit_pin_pressed(HAL_GPIO_ReadPin(GPIOC, GPIO_PIN_15), LIMIT1_ACTIVE_LOW);
  limit2_pressed = limit_pin_pressed(HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_0), LIMIT2_ACTIVE_LOW);
  limit3_pressed = limit_pin_pressed(HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_1), LIMIT3_ACTIVE_LOW);
}

static void motor_stop(void) {
  HAL_GPIO_WritePin(GPIOA, GPIO_PIN_15, GPIO_PIN_RESET); // MTA_EN
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_13, GPIO_PIN_RESET); // MTB_EN

  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_3, GPIO_PIN_RESET);  // MTA_IN1
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_4, GPIO_PIN_RESET);  // MTA_IN2
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_12, GPIO_PIN_RESET); // MTB_IN3
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_5, GPIO_PIN_RESET);  // MTB_IN4
}

static void motor_a_drive(int8_t dir) {
  HAL_GPIO_WritePin(GPIOA, GPIO_PIN_15, dir == 0 ? GPIO_PIN_RESET : GPIO_PIN_SET);

  if (dir > 0) {
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_3, GPIO_PIN_SET);   // MTA_IN1
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_4, GPIO_PIN_RESET); // MTA_IN2
  } else if (dir < 0) {
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_3, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_4, GPIO_PIN_SET);
  } else {
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_3, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_4, GPIO_PIN_RESET);
  }
}

static void motor_b_drive(int8_t dir) {
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_13, dir == 0 ? GPIO_PIN_RESET : GPIO_PIN_SET);

  if (dir > 0) {
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_12, GPIO_PIN_SET);  // MTB_IN3
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_5, GPIO_PIN_RESET); // MTB_IN4
  } else if (dir < 0) {
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_12, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_5, GPIO_PIN_SET);
  } else {
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_12, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_5, GPIO_PIN_RESET);
  }
}

static void motor_forward(void) {
  motor_a_drive(1);
  motor_b_drive(1);
}

static void motor_backward(void) {
  motor_a_drive(-1);
  motor_b_drive(-1);
}

static void motor_turn_left(void) {
  motor_a_drive(0);
  motor_b_drive(1);
}

static void motor_turn_right(void) {
  motor_a_drive(1);
  motor_b_drive(0);
}

static int str_starts_with(const char *str, const char *prefix) {
  while (*prefix) {
    if (*str++ != *prefix++) return 0;
  }
  return 1;
}

static void uart_process_command(char *cmd) {
  /* Remove trailing \r or \n */
  char *p = cmd;
  while (*p) {
    if (*p == '\r' || *p == '\n') { *p = '\0'; break; }
    p++;
  }

  if (strcmp(cmd, "PING") == 0) {
    uart_print("PONG\r\n");
    return;
  }

  if (str_starts_with(cmd, "MOTOR ")) {
    char *arg = cmd + 6;

    /* MOTOR STOP is always accepted (safety command) */
    if (strcmp(arg, "STOP") == 0) {
      motor_stop();
      uart_print("OK\r\n");
      return;
    }

    /* Other motor commands blocked if limit switch pressed */
    update_limit_state();
    if (limit1_pressed || limit2_pressed || limit3_pressed) {
      motor_stop();
      uart_print("LIMIT_STOP\r\n");
      return;
    }

    if (strcmp(arg, "FORWARD") == 0) { motor_forward(); }
    else if (strcmp(arg, "BACKWARD") == 0) { motor_backward(); }
    else if (strcmp(arg, "LEFT") == 0) { motor_turn_left(); }
    else if (strcmp(arg, "RIGHT") == 0) { motor_turn_right(); }
    else { uart_print("ERR UNKNOWN\r\n"); return; }

    uart_print("OK\r\n");
    return;
  }

  if (str_starts_with(cmd, "LED_POWER ")) {
    char *arg = cmd + 10;
    if (strcmp(arg, "ON") == 0) {
      HAL_GPIO_WritePin(GPIOB, GPIO_PIN_14, GPIO_PIN_SET);
    } else if (strcmp(arg, "OFF") == 0) {
      HAL_GPIO_WritePin(GPIOB, GPIO_PIN_14, GPIO_PIN_RESET);
    } else { uart_print("ERR UNKNOWN\r\n"); return; }
    uart_print("OK\r\n");
    return;
  }

  if (str_starts_with(cmd, "LED_MODE ")) {
    char *arg = cmd + 9;
    if (strcmp(arg, "ON") == 0) {
      HAL_GPIO_WritePin(GPIOC, GPIO_PIN_13, GPIO_PIN_SET);
    } else if (strcmp(arg, "OFF") == 0) {
      HAL_GPIO_WritePin(GPIOC, GPIO_PIN_13, GPIO_PIN_RESET);
    } else { uart_print("ERR UNKNOWN\r\n"); return; }
    uart_print("OK\r\n");
    return;
  }

  if (strcmp(cmd, "READ ULTRA") == 0) {
    int32_t f = ultrasonic_read_cm(GPIOB, GPIO_PIN_0, GPIOB, GPIO_PIN_7);
    HAL_Delay(60);
    int32_t b = ultrasonic_read_cm(GPIOB, GPIO_PIN_6, GPIOB, GPIO_PIN_1);
    char msg[64];
    snprintf(msg, sizeof(msg), "ULTRA F:%ld B:%ld\r\n", f, b);
    uart_print(msg);
    return;
  }

  if (strcmp(cmd, "READ ENC") == 0) {
    char msg[64];
    snprintf(msg, sizeof(msg), "ENC E1:%ld E2:%ld\r\n", enc1_count, enc2_count);
    uart_print(msg);
    return;
  }

  if (strcmp(cmd, "READ ENC_RAW") == 0) {
    uint8_t e1a = HAL_GPIO_ReadPin(GPIOC, GPIO_PIN_14);
    uint8_t e1b = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_3);
    uint8_t e2a = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_2);
    uint8_t e2b = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_8);
    char msg[96];
    snprintf(msg, sizeof(msg), "ENC_RAW E1A:%d E1B:%d E2A:%d E2B:%d\r\n",
             e1a, e1b, e2a, e2b);
    uart_print(msg);
    return;
  }

  if (strcmp(cmd, "READ LIMIT") == 0) {
    update_limit_state();
    char msg[64];
    snprintf(msg, sizeof(msg), "LIMIT L1:%d L2:%d L3:%d\r\n",
             limit1_pressed, limit2_pressed, limit3_pressed);
    uart_print(msg);
    return;
  }

  if (strcmp(cmd, "READ LIMIT_RAW") == 0) {
    uint8_t r1 = HAL_GPIO_ReadPin(GPIOC, GPIO_PIN_15);
    uint8_t r2 = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_0);
    uint8_t r3 = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_1);
    update_limit_state();
    char msg[96];
    snprintf(msg, sizeof(msg),
             "LIMIT_RAW R1:%d R2:%d R3:%d L1:%d L2:%d L3:%d POL:%d%d%d\r\n",
             r1, r2, r3, limit1_pressed, limit2_pressed, limit3_pressed,
             LIMIT1_ACTIVE_LOW, LIMIT2_ACTIVE_LOW, LIMIT3_ACTIVE_LOW);
    uart_print(msg);
    return;
  }

  if (strcmp(cmd, "READ ALL") == 0) {
    int32_t f = ultrasonic_read_cm(GPIOB, GPIO_PIN_0, GPIOB, GPIO_PIN_7);
    HAL_Delay(60);
    int32_t b = ultrasonic_read_cm(GPIOB, GPIO_PIN_6, GPIOB, GPIO_PIN_1);
    update_limit_state();
    char msg[128];
    snprintf(msg, sizeof(msg),
             "ALL F:%ld B:%ld E1:%ld E2:%ld L1:%d L2:%d L3:%d\r\n",
             f, b, enc1_count, enc2_count,
             limit1_pressed, limit2_pressed, limit3_pressed);
    uart_print(msg);
    return;
  }

  if (strcmp(cmd, "RST ENC") == 0) {
    enc1_count = 0;
    enc2_count = 0;
    encoder_init_state();
    uart_print("OK\r\n");
    return;
  }

  uart_print("ERR UNKNOWN\r\n");
}

/* USER CODE END 0 */

int main(void) {
  HAL_Init();

  SystemClock_Config();

  MX_GPIO_Init();
  MX_TIM2_Init();
  MX_I2C1_Init();
  MX_USART1_UART_Init();

  HAL_TIM_Base_Start(&htim2);

  encoder_init_state();
  update_limit_state();

  /* LED active-high */
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_14, GPIO_PIN_SET);   // LED_POWER ON
  HAL_GPIO_WritePin(GPIOC, GPIO_PIN_13, GPIO_PIN_RESET); // LED_MODE OFF

  motor_stop();

  uart_print("KT_ROBOT boot OK\r\n");

  uint8_t rx_byte = 0;

  while (1) {
    /* Poll UART for incoming byte (non-blocking, 1ms timeout) */
    if (HAL_UART_Receive(&huart1, &rx_byte, 1, 1) == HAL_OK) {
      if (rx_byte == '\n' || rx_byte == '\r') {
        if (uart_rx_idx > 0) {
          uart_rx_buf[uart_rx_idx] = '\0';
          uart_process_command(uart_rx_buf);
          uart_rx_idx = 0;
        }
      } else {
        if (uart_rx_idx < sizeof(uart_rx_buf) - 1) {
          uart_rx_buf[uart_rx_idx++] = (char)rx_byte;
        } else {
          /* Buffer overflow - reset */
          uart_rx_idx = 0;
        }
      }
    }

    /* Background safety: if limit switch pressed, force motor stop */
    update_limit_state();
    if (limit1_pressed || limit2_pressed || limit3_pressed) {
      motor_stop();
    }
  }
}

/**
 * @brief System Clock Configuration
 * @retval None
 */
void SystemClock_Config(void) {
  RCC_OscInitTypeDef RCC_OscInitStruct = {0};
  RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};

  __HAL_RCC_AFIO_CLK_ENABLE();
  __HAL_RCC_PWR_CLK_ENABLE();

  /*
   * HSE 8MHz, PLL x9 = 72MHz
   * LSE disabled in CubeMX because PC14/PC15 are GPIO/EXTI.
   */
  RCC_OscInitStruct.OscillatorType = RCC_OSCILLATORTYPE_HSE;
  RCC_OscInitStruct.HSEState = RCC_HSE_ON;
  RCC_OscInitStruct.HSEPredivValue = RCC_HSE_PREDIV_DIV1;
  RCC_OscInitStruct.HSIState = RCC_HSI_ON;

  RCC_OscInitStruct.PLL.PLLState = RCC_PLL_ON;
  RCC_OscInitStruct.PLL.PLLSource = RCC_PLLSOURCE_HSE;
  RCC_OscInitStruct.PLL.PLLMUL = RCC_PLL_MUL9;

  if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK) {
    Error_Handler();
  }

  RCC_ClkInitStruct.ClockType = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK |
                                RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;

  RCC_ClkInitStruct.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
  RCC_ClkInitStruct.AHBCLKDivider = RCC_SYSCLK_DIV1;
  RCC_ClkInitStruct.APB1CLKDivider = RCC_HCLK_DIV2;
  RCC_ClkInitStruct.APB2CLKDivider = RCC_HCLK_DIV1;

  if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_2) != HAL_OK) {
    Error_Handler();
  }
}

/**
 * @brief I2C1 Initialization Function
 * @param None
 * @retval None
 */
static void MX_I2C1_Init(void) {
  __HAL_RCC_I2C1_CLK_ENABLE();

  hi2c1.Instance = I2C1;
  hi2c1.Init.ClockSpeed = 100000;
  hi2c1.Init.DutyCycle = I2C_DUTYCYCLE_2;
  hi2c1.Init.OwnAddress1 = 0;
  hi2c1.Init.AddressingMode = I2C_ADDRESSINGMODE_7BIT;
  hi2c1.Init.DualAddressMode = I2C_DUALADDRESS_DISABLE;
  hi2c1.Init.OwnAddress2 = 0;
  hi2c1.Init.GeneralCallMode = I2C_GENERALCALL_DISABLE;
  hi2c1.Init.NoStretchMode = I2C_NOSTRETCH_DISABLE;

  if (HAL_I2C_Init(&hi2c1) != HAL_OK) {
    Error_Handler();
  }
}

/**
 * @brief TIM2 Initialization Function
 * @param None
 * @retval None
 */
static void MX_TIM2_Init(void) {
  TIM_ClockConfigTypeDef sClockSourceConfig = {0};

  __HAL_RCC_TIM2_CLK_ENABLE();

  htim2.Instance = TIM2;
  htim2.Init.Prescaler = 71;
  htim2.Init.CounterMode = TIM_COUNTERMODE_UP;
  htim2.Init.Period = 65535;
  htim2.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
  htim2.Init.AutoReloadPreload = TIM_AUTORELOAD_PRELOAD_DISABLE;

  if (HAL_TIM_Base_Init(&htim2) != HAL_OK) {
    Error_Handler();
  }

  sClockSourceConfig.ClockSource = TIM_CLOCKSOURCE_INTERNAL;

  if (HAL_TIM_ConfigClockSource(&htim2, &sClockSourceConfig) != HAL_OK) {
    Error_Handler();
  }
}

/**
 * @brief USART1 Initialization Function
 * @param None
 * @retval None
 */
static void MX_USART1_UART_Init(void) {
  __HAL_RCC_USART1_CLK_ENABLE();

  huart1.Instance = USART1;
  huart1.Init.BaudRate = 115200;
  huart1.Init.WordLength = UART_WORDLENGTH_8B;
  huart1.Init.StopBits = UART_STOPBITS_1;
  huart1.Init.Parity = UART_PARITY_NONE;
  huart1.Init.Mode = UART_MODE_TX_RX;
  huart1.Init.HwFlowCtl = UART_HWCONTROL_NONE;
  huart1.Init.OverSampling = UART_OVERSAMPLING_16;

  if (HAL_UART_Init(&huart1) != HAL_OK) {
    Error_Handler();
  }
}

/**
 * @brief GPIO Initialization Function
 * @param None
 * @retval None
 */
static void MX_GPIO_Init(void) {
  GPIO_InitTypeDef GPIO_InitStruct = {0};

  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();
  __HAL_RCC_GPIOC_CLK_ENABLE();
  __HAL_RCC_GPIOD_CLK_ENABLE();
  __HAL_RCC_AFIO_CLK_ENABLE();

  /*
   * Keep SWD on PA13/PA14.
   * Disable JTAG to free PA15, PB3, PB4.
   */
  __HAL_AFIO_REMAP_SWJ_NOJTAG();

  /*
   * I2C1 remap to PB8/PB9.
   */
  __HAL_AFIO_REMAP_I2C1_ENABLE();

  /* Initial output levels */
  HAL_GPIO_WritePin(GPIOA, GPIO_PIN_15, GPIO_PIN_RESET);

  HAL_GPIO_WritePin(GPIOB,
                    GPIO_PIN_0 | GPIO_PIN_3 | GPIO_PIN_4 | GPIO_PIN_5 |
                        GPIO_PIN_6 | GPIO_PIN_12 | GPIO_PIN_13 | GPIO_PIN_14,
                    GPIO_PIN_RESET);

  HAL_GPIO_WritePin(GPIOC, GPIO_PIN_13, GPIO_PIN_RESET);

  /* PC13 = LED_MODE output */
  GPIO_InitStruct.Pin = GPIO_PIN_13;
  GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(GPIOC, &GPIO_InitStruct);

  /* PC14 = ENC1_A EXTI, PC15 = LIMIT_1 EXTI */
  GPIO_InitStruct.Pin = GPIO_PIN_14 | GPIO_PIN_15;
  GPIO_InitStruct.Mode = GPIO_MODE_IT_RISING_FALLING;
  GPIO_InitStruct.Pull = GPIO_PULLUP;
  HAL_GPIO_Init(GPIOC, &GPIO_InitStruct);

  /* PA15 = MTA_EN output */
  GPIO_InitStruct.Pin = GPIO_PIN_15;
  GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);

  /*
   * PA0 = LIMIT_2 EXTI
   * PA1 = LIMIT_3 EXTI
   * PA2 = ENC2_A EXTI
   */
  GPIO_InitStruct.Pin = GPIO_PIN_0 | GPIO_PIN_1 | GPIO_PIN_2;
  GPIO_InitStruct.Mode = GPIO_MODE_IT_RISING_FALLING;
  GPIO_InitStruct.Pull = GPIO_PULLUP;
  HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);

  /* PA3 = ENC1_B EXTI, PA8 = ENC2_B EXTI — need interrupts on both channels */
  GPIO_InitStruct.Pin = GPIO_PIN_3 | GPIO_PIN_8;
  GPIO_InitStruct.Mode = GPIO_MODE_IT_RISING_FALLING;
  GPIO_InitStruct.Pull = GPIO_PULLUP;
  HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);

  /* PA4, PA5, PA6, PA7, PA11, PA12 unused = Analog */
  GPIO_InitStruct.Pin = GPIO_PIN_4 | GPIO_PIN_5 | GPIO_PIN_6 | GPIO_PIN_7 |
                        GPIO_PIN_11 | GPIO_PIN_12;
  GPIO_InitStruct.Mode = GPIO_MODE_ANALOG;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);

  /* PA9 = USART1_TX */
  GPIO_InitStruct.Pin = GPIO_PIN_9;
  GPIO_InitStruct.Mode = GPIO_MODE_AF_PP;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_HIGH;
  HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);

  /* PA10 = USART1_RX */
  GPIO_InitStruct.Pin = GPIO_PIN_10;
  GPIO_InitStruct.Mode = GPIO_MODE_INPUT;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);

  /*
   * PB0 = TRIG_F output
   * PB3 = MTA_IN1 output
   * PB4 = MTA_IN2 output
   * PB5 = MTB_IN4 output
   * PB6 = TRIG_B output
   * PB12 = MTB_IN3 output
   * PB13 = MTB_EN output
   * PB14 = LED_POWER output
   */
  GPIO_InitStruct.Pin = GPIO_PIN_0 | GPIO_PIN_3 | GPIO_PIN_4 | GPIO_PIN_5 |
                        GPIO_PIN_6 | GPIO_PIN_12 | GPIO_PIN_13 | GPIO_PIN_14;
  GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(GPIOB, &GPIO_InitStruct);

  /* PB1 = ECHO_B input, PB7 = ECHO_F input, PB15 = INT input */
  GPIO_InitStruct.Pin = GPIO_PIN_1 | GPIO_PIN_7 | GPIO_PIN_15;
  GPIO_InitStruct.Mode = GPIO_MODE_INPUT;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  HAL_GPIO_Init(GPIOB, &GPIO_InitStruct);

  /* PB2, PB10, PB11 unused = Analog */
  GPIO_InitStruct.Pin = GPIO_PIN_2 | GPIO_PIN_10 | GPIO_PIN_11;
  GPIO_InitStruct.Mode = GPIO_MODE_ANALOG;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  HAL_GPIO_Init(GPIOB, &GPIO_InitStruct);

  /* PB8 = I2C1_SDA, PB9 = I2C1_SCL */
  GPIO_InitStruct.Pin = GPIO_PIN_8 | GPIO_PIN_9;
  GPIO_InitStruct.Mode = GPIO_MODE_AF_OD;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_HIGH;
  HAL_GPIO_Init(GPIOB, &GPIO_InitStruct);

  /*
   * NVIC:
   * EXTI0      = PA0 LIMIT_2
   * EXTI1      = PA1 LIMIT_3
   * EXTI2      = PA2 ENC2_A
   * EXTI15_10  = PC14 ENC1_A + PC15 LIMIT_1
   */
  HAL_NVIC_SetPriority(EXTI0_IRQn, 0, 0);
  HAL_NVIC_EnableIRQ(EXTI0_IRQn);

  HAL_NVIC_SetPriority(EXTI1_IRQn, 0, 0);
  HAL_NVIC_EnableIRQ(EXTI1_IRQn);

  HAL_NVIC_SetPriority(EXTI2_IRQn, 0, 0);
  HAL_NVIC_EnableIRQ(EXTI2_IRQn);

  HAL_NVIC_SetPriority(EXTI3_IRQn, 0, 0);
  HAL_NVIC_EnableIRQ(EXTI3_IRQn);

  HAL_NVIC_SetPriority(EXTI9_5_IRQn, 0, 0);
  HAL_NVIC_EnableIRQ(EXTI9_5_IRQn);

  HAL_NVIC_SetPriority(EXTI15_10_IRQn, 0, 0);
  HAL_NVIC_EnableIRQ(EXTI15_10_IRQn);
}

/* USER CODE BEGIN 4 */

void HAL_GPIO_EXTI_Callback(uint16_t GPIO_Pin) {
  /* Encoder 1: trigger on BOTH channel A (PC14) and channel B (PA3) */
  if (GPIO_Pin == GPIO_PIN_14 || GPIO_Pin == GPIO_PIN_3) {
    uint8_t a = HAL_GPIO_ReadPin(GPIOC, GPIO_PIN_14);
    uint8_t b = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_3);

    encoder_update(&enc1_count, &enc1_prev_state, a, b, 0);
  }

  /* Encoder 2: trigger on BOTH channel A (PA2) and channel B (PA8) */
  if (GPIO_Pin == GPIO_PIN_2 || GPIO_Pin == GPIO_PIN_8) {
    uint8_t a = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_2);
    uint8_t b = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_8);

    encoder_update(&enc2_count, &enc2_prev_state, a, b, 0);
  }

  if (GPIO_Pin == GPIO_PIN_15 || GPIO_Pin == GPIO_PIN_0 ||
      GPIO_Pin == GPIO_PIN_1) {
    update_limit_state();
  }
}

/* USER CODE END 4 */

void Error_Handler(void) {
  __disable_irq();

  while (1) {
    HAL_GPIO_TogglePin(GPIOB, GPIO_PIN_14);
    HAL_Delay(150);
  }
}

#ifdef USE_FULL_ASSERT
void assert_failed(uint8_t *file, uint32_t line) {
  (void)file;
  (void)line;
}
#endif
