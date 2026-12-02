"""Insert the completed compatibility measurements into the report and README."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'submission'


def main():
    base=ROOT/'evidence/iron_compatibility'
    sequential=json.loads((base/'evaluation_100/summary.json').read_text())
    matched=json.loads((base/'matched_70001/summary.json').read_text())
    assert sequential['episodes']==matched['episodes']==100
    passed=round(sequential['success_rate']*100)
    matched_passed=round(matched['success_rate']*100)
    source=ROOT/'report.tex'
    text=source.read_text()
    old='42 僅為示例，可換任意 seed；此入口不啟動模擬器、不需要 GUI，也不假設已起飛。另附 Iron／Python 3.10 相容性測試，使用獨立 seed 90001；完整結果、版本及環境前置檢查見 \\texttt{evidence/iron\\_compatibility/}。原生訓練與 Iron 評估分開保存，不以軟體可載入推論未量測的成功率。'
    new=('42 僅為示例；入口不啟動模擬器、不需 GUI、不假設已起飛。另在 Iron／Gazebo 11.10.2、'
         f'Python 3.10、PyTorch 2.6 CPU 測得：seed 70001（八環境）{matched_passed}/100、'
         f'seed 90001（單環境）{passed}/100。這些結果另列，不混入原生 99\\%；不同目標序列亦不能用來單獨歸因版本差異。'
         '版本與逐局紀錄見 \\texttt{evidence/iron\\_compatibility/}。')
    assert old in text,'Report compatibility paragraph was already edited; review before overwriting'
    source.write_text(text.replace(old,new))
    readme=ROOT/'README.md'
    text=readme.read_text()
    old='- 另附 ROS 2 Iron／Python 3.10 的相容性評估；其 seed、版本及最終結果以 `evidence/iron_compatibility/` 為準，不和 Humble 的 99% 混算。'
    new=(f'- ROS 2 Iron／Python 3.10／PyTorch 2.6 CPU：相同 seed 70001 的八環境 100 局為 **{matched_passed}%**；'
         f'另一個 seed 90001 的單環境 100 局為 **{passed}%**，mean reward **{sequential["mean_episode_reward"]:.3f}**。'
         '版本與完整紀錄見 `evidence/iron_compatibility/`，不和 Humble 的 99% 混算。')
    assert old in text
    readme.write_text(text.replace(old,new))
    print('Completed measurements inserted:',matched_passed,passed)


if __name__=='__main__':
    main()
