from itertools import product
from mip import Model, BINARY, OptimizationStatus
import numpy as np


# def jssp_solver(times, machines, n_samples):
#     times = np.array(times)
    
#     n, m = np.shape(times)
    
    
#     pass


def sample_feasible_solutions_with_deadlock_detection(n, m, times, machines, n_samples):
    solutions = []
    M = sum(times[i][j] for i in range(n) for j in range(m))
    
    # Initialize the base model
    model = Model('JSSP')
    c = model.add_var(name="C")
    x = [[model.add_var(name=f'x({j+1},{i+1})') for i in range(m)] for j in range(n)]
    y = [[[model.add_var(var_type=BINARY, name=f'y({j+1},{k+1},{i+1})')
           for i in range(m)] for k in range(n)] for j in range(n)]

    model.objective = c

    # Add constraints
    for (j, i) in product(range(n), range(1, m)):
        model += x[j][machines[j][i]] - x[j][machines[j][i-1]] >= times[j][machines[j][i-1]]

    for (j, k) in product(range(n), range(n)):
        if k != j:
            for i in range(m):
                model += x[j][i] - x[k][i] + M * y[j][k][i] >= times[k][i]
                model += -x[j][i] + x[k][i] - M * y[j][k][i] >= times[j][i] - M

    for j in range(n):
        model += c - x[j][machines[j][m - 1]] >= times[j][machines[j][m - 1]]

    # Start sampling solutions
    for _ in range(n_samples):
        status = model.optimize()

        if status == OptimizationStatus.OPTIMAL:
            current_solution = []
            for (j, i) in product(range(n), range(m)):
                current_solution.append((j, i, x[j][i].x))
            
            # Add current solution to the list
            solutions.append(current_solution)
            print(f"Solution {_+1}: {current_solution}")

            # Add constraint to exclude this solution
            model += (sum((1 - var if abs(var.x - x[j][i].x) < 1e-6 else var)
                          for (j, i), var in zip(product(range(n), range(m)), sum(x, []))) >= 1)
        else:
            print("No more feasible solutions found.")
            break

    return solutions