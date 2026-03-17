import os
import csv
import glob

def load_checklist(checklist_path):
    """Загружает чек-лист правил из CSV-файла с обработкой ошибок"""
    rules = []
    try:
        with open(checklist_path, 'r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            # Проверяем наличие обязательных колонок
            required_columns = {'rule_id', 'rule_type', 'pattern', 'severity', 'comment'}
            if not required_columns.issubset(reader.fieldnames):
                missing = required_columns - set(reader.fieldnames)
                raise ValueError(f"В CSV-файле отсутствуют обязательные колонки: {missing}")

            for row_num, row in enumerate(reader, start=2):
                # Проверяем, что все обязательные поля заполнены
                if not row['rule_id']:
                    print(f"Предупреждение: пропущено поле rule_id в строке {row_num}, пропускаем...")
                    continue
                if not row['pattern']:
                    print(f"Предупреждение: пропущено поле pattern в строке {row_num}, пропускаем...")
                    continue
                rules.append(row)
    except FileNotFoundError:
        print(f"Ошибка: файл чек-листа не найден: {checklist_path}")
        exit(1)
    except UnicodeDecodeError:
        print("Ошибка: проблема с кодировкой файла. Убедитесь, что файл сохранён в UTF-8.")
        exit(1)
    except Exception as e:
        print(f"Неожиданная ошибка при загрузке чек-листа: {e}")
        exit(1)

    if not rules:
        print("Ошибка: не удалось загрузить ни одного правила из чек-листа.")
        exit(1)

    return rules

def check_contract(contract_text, rules):
    """Проверяет договор по всем правилам и возвращает результаты"""
    results = []

    for rule in rules:
        rule_id = rule['rule_id']
        rule_type = rule['rule_type']
        pattern = rule['pattern']
        severity = rule['severity']
        comment = rule['comment']

        # Поиск шаблона в тексте договора (без учёта регистра)
        found = pattern.lower() in contract_text.lower()

        # Определение статуса в зависимости от типа правила
        if rule_type == 'required':
            status = 'FOUND' if found else 'MISSING'
        else:  # risk
            status = 'FOUND_RISK' if found else 'NOT_FOUND'

        results.append({
            'rule_id': rule_id,
            'rule_type': rule_type,
            'severity': severity,
            'pattern': pattern,
            'status': status,
            'comment': comment
        })

    return results

def generate_detailed_report(all_results, output_path):
    """Создаёт детальный отчёт в CSV-формате"""
    fieldnames = ['contract_file', 'rule_id', 'rule_type', 'severity', 'pattern', 'status', 'comment']

    with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_results)

def generate_summary(summary_data, output_path):
    """Создаёт краткое резюме проверки"""
    with open(output_path, 'w', encoding='utf-8') as file:
        file.write("РЕЗЮМЕ ПРОВЕРКИ ДОГОВОРОВ\n")
        file.write("=" * 40 + "\n\n")

        file.write(f"Проверено договоров: {summary_data['total_contracts']}\n")
        file.write(f"Критичных замечаний: {summary_data['critical_issues']}\n\n")

        for contract_name, issues in summary_data['contract_issues'].items():
            file.write(f"Договор: {contract_name}\n")
            if not issues:
                file.write("  - Замечаний не обнаружено\n")
            else:
                for issue in issues[:5]:  # Максимум 5 ключевых выводов
                    file.write(f"  - {issue}\n")
            file.write("\n")

def main():
    # Пути к папкам (относительные пути от корня проекта)
    contracts_dir = '../data/contracts_txt'
    checklist_path = '../data/contract_checklist.csv'
    reports_dir = '../reports'

    # Создание папки для отчётов, если её нет
    os.makedirs(reports_dir, exist_ok=True)

    # Загрузка чек-листа
    rules = load_checklist(checklist_path)

    all_results = []
    contract_issues_summary = {}
    critical_issues_count = 0
    total_contracts = 0

    # Обработка всех TXT-файлов в папке с договорами
    contract_files = glob.glob(os.path.join(contracts_dir, '*.txt'))

    if not contract_files:
        print(f"Ошибка: не найдено TXT-файлов в папке {contracts_dir}")
        exit(1)

    for contract_file in contract_files:
        total_contracts += 1
        contract_name = os.path.basename(contract_file)

        try:
            # Чтение текста договора
            with open(contract_file, 'r', encoding='utf-8') as file:
                contract_text = file.read()
        except FileNotFoundError:
            print(f"Ошибка: файл договора не найден: {contract_file}")
            continue
        except UnicodeDecodeError:
            print(f"Ошибка: проблема с кодировкой файла договора: {contract_file}")
            continue
        except Exception as e:
            print(f"Ошибка при чтении файла {contract_file}: {e}")
            continue

        # Проверка договора по всем правилам
        contract_results = check_contract(contract_text, rules)

        # Добавление имени файла к каждому результату
        for result in contract_results:
            result['contract_file'] = contract_name
            all_results.append(result)

            # Сбор данных для резюме
            if result['status'] in ['MISSING', 'FOUND_RISK']:
                if result['severity'] == 'Критично':
                    critical_issues_count += 1

                if contract_name not in contract_issues_summary:
                    contract_issues_summary[contract_name] = []

                issue_text = f"{result['status']}: '{result['pattern']}' ({result['severity']})"
                contract_issues_summary[contract_name].append(issue_text)

    # Генерация отчётов
    detailed_report_path = os.path.join(reports_dir, 'contract_issues.csv')
    generate_detailed_report(all_results, detailed_report_path)

    summary_data = {
        'total_contracts': total_contracts,
        'critical_issues': critical_issues_count,
        'contract_issues': contract_issues_summary
    }

    summary_report_path = os.path.join(reports_dir, 'contract_summary.txt')
    generate_summary(summary_data, summary_report_path)

    print(f"Проверка завершена!")
    print(f"Детальный отчёт: {detailed_report_path}")
    print(f"Краткое резюме: {summary_report_path}")

if __name__ == '__main__':
    main()